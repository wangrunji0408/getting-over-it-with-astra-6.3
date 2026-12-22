#import <CoreAudio/HostTime.h>
#import <Cocoa/Cocoa.h>
#import <QuartzCore/CAMetalLayer.h>
#import <Metal/Metal.h>
#import <AudioUnit/AudioUnit.h>
#import <objc/runtime.h>
#import <mach-o/dyld.h>
#include <atomic>
#include <sys/socket.h>
#include <unistd.h>
static FILE *journal,*sound;
static int ctl,video;
static std::atomic<bool> record(false);
static double beginTime;
static void mix();
static std::atomic<long> ticks(0);
static void tick(char *pc,float *st){
 static long t=0;
 static char *base=nullptr;
 if(!base){
  for(int i=0;i<_dyld_image_count();i++)if(strstr(_dyld_get_image_name(i),"GameAssembly.dylib"))base=(char*)_dyld_get_image_header(i);
  if(!base)return;
  auto resolve=(void*(*)(const char*))(base+0x278bec);
  auto limit=(void(*)(int))resolve("UnityEngine.Application::set_targetFrameRate");
  auto capture=(void(*)(float))resolve("UnityEngine.Time::set_captureDeltaTime");
  auto sync=(void(*)(int))resolve("UnityEngine.QualitySettings::set_vSyncCount");
  if(sync)sync(0);
  if(limit)limit(120);
  if(!capture)_exit(77);
  capture(1.f/60.f);
  fprintf(journal,"Player start %p limit %p\n",base,limit);
 }
 float data[32]={};
 memcpy(data,st,24);
 data[8]=((float(*)(void*))(base+0x205a91c))(nullptr);
 data[9]=1.f/120;
 data[10]=data[1]>472.598;
 data[11]=pc[0xb2];
 data[12]=pc[0x90];
 data[13]=pc[0x118];
 data[14]=pc[0x119];
 struct {float x,y;int flag;} a;
 if(send(ctl,data,sizeof(data),0)!=sizeof(data)||recv(ctl,&a,sizeof(a),MSG_WAITALL)!=sizeof(a))_exit(0);
 if(a.flag==1 && !record){beginTime=CACurrentMediaTime();record=true;fprintf(journal,"capture %.6f\n",beginTime);}
 if(a.flag==2)record=false;
 if(record){
  long k=++ticks;
  if(k%2==0){
   static double prev=0;
   double now=CACurrentMediaTime();
   if(now-prev<.00855)usleep((int)((.00855-now+prev)*1000000));
   prev=CACurrentMediaTime();
  }
  mix();
 }
 st[6]=a.x;st[7]=a.y;
 t++;
}
static AURenderCallbackStruct saved;
static std::atomic<int> mode(0);
static AudioTimeStamp sample={};
static OSStatus render(void*,AudioUnitRenderActionFlags* flags,const AudioTimeStamp* ts,UInt32 bus,UInt32 frames,AudioBufferList* io){
 if(!record && !mode.load()){
  mode=1;
  saved.inputProc(saved.inputProcRefCon,flags,ts,bus,frames,io);
  sample=*ts;
  mode=0;
 }
 for(unsigned j=0;j<io->mNumberBuffers;j++)memset(io->mBuffers[j].mData,0,io->mBuffers[j].mDataByteSize);
 return noErr;
}
static void mix(){
 while(mode.load()==1) usleep(50);
 mode=2;
 static int pending=0;
 pending+=400;
 while(pending>=1024){
  alignas(64) float audio[2048]={};
  AudioBufferList list={1,{{2,sizeof(audio),audio}}};
  AudioUnitRenderActionFlags flags=0;
  sample.mSampleTime+=1024;
  sample.mHostTime+=AudioConvertNanosToHostTime(21333333);
  auto r=saved.inputProc(saved.inputProcRefCon,&flags,&sample,0,1024,&list);
  if(r)fprintf(journal,"audio error %d\n",r);
  fwrite(audio,4,2048,sound);
  pending-=1024;
 }
}
static OSStatus setProp(AudioUnit unit,AudioUnitPropertyID prop,AudioUnitScope scope,AudioUnitElement el,const void* data,UInt32 n){
 if(prop==kAudioUnitProperty_SetRenderCallback && n==sizeof(saved) && ((AURenderCallbackStruct*)data)->inputProc && journal){
  saved=*(AURenderCallbackStruct*)data;
  AURenderCallbackStruct replace={render,nullptr};
  fprintf(journal,"audio callback\n");
  AudioStreamBasicDescription fmt={};UInt32 len=sizeof(fmt);
  AudioUnitGetProperty(unit,kAudioUnitProperty_StreamFormat,scope,el,&fmt,&len);
  fprintf(journal,"rate %.1f flags %u bits %u\n",fmt.mSampleRate,fmt.mFormatFlags,fmt.mBitsPerChannel);
  return AudioUnitSetProperty(unit,prop,scope,el,&replace,n);
 }
 return AudioUnitSetProperty(unit,prop,scope,el,data,n);
}
__attribute__((used,section("__DATA,__interpose"))) static const struct {void *a,*b;} pair1={(void*)setProp,(void*)AudioUnitSetProperty};
static long frameNo=-1;
static void grab(id<MTLCommandBuffer> cmd,id<CAMetalDrawable> drawable){
 id<MTLTexture> tex=drawable.texture;
 int w=(int)tex.width,h=(int)tex.height;
 static int last=0;
 if(w!=last){fprintf(journal,"texture %d %d fmt %lu fbo %d\n",w,h,(long)tex.pixelFormat,tex.framebufferOnly);last=w;}
 static int nshow=0;if(++nshow%120==0)fprintf(journal,"show %d rec %d w %d h %d\n",nshow,(int)record.load(),w,h);
 if(!record||tex.framebufferOnly||w!=1920||h!=1080)return;
 double dt=CACurrentMediaTime()-beginTime;
 long target=frameNo+1;
 long physics=(ticks.load()-1)/2;
 if(target+1<physics)target=physics-1;
 if(target>physics+1)return;
 if(getenv("BENCH30") && target>1799)target=1799;
 if(frameNo>=target)return;
 int copies=(int)MIN(12,target-frameNo);
 frameNo=target;
 if(copies>1)fprintf(journal,"pad %d\n",copies-1);
 if(target%120==0)fprintf(journal,"frame %ld %.4f ticks %ld\n",target,dt,ticks.load());
 id<MTLBuffer> buf=[tex.device newBufferWithLength:w*h*4 options:MTLResourceStorageModeShared];
 id<MTLBlitCommandEncoder> enc=[cmd blitCommandEncoder];
 [enc copyFromTexture:tex sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0) sourceSize:MTLSizeMake(w,h,1) toBuffer:buf destinationOffset:0 destinationBytesPerRow:w*4 destinationBytesPerImage:w*h*4];
 [enc endEncoding];
 [cmd addCompletedHandler:^(id<MTLCommandBuffer> completed){
  for(int i=0;i<copies;i++){
   char *p=(char*)buf.contents;int rem=w*h*4;
   while(rem>0){int n=(int)write(video,p,rem);if(n<=0){fprintf(journal,"failed %d fd=%d\n",errno,video);return;}rem-=n;p+=n;}
  }
 }];
}
static IMP pres,at,after,nextD,commitD;
static id<CAMetalDrawable> latest;
static void commit(id cmd,SEL s){
 if(record && latest){
  id<CAMetalDrawable> cur=latest;
  latest=nil;
  grab(cmd,cur);
 }
 ((void(*)(id,SEL))commitD)(cmd,s);
}
static void show(id c,SEL s,id d){latest=nil;grab(c,d);((void(*)(id,SEL,id))pres)(c,s,d);}
static void showAt(id c,SEL s,id d,double t){latest=nil;grab(c,d);((void(*)(id,SEL,id,double))at)(c,s,d,t);}
static void showAfter(id c,SEL s,id d,double t){latest=nil;grab(c,d);((void(*)(id,SEL,id,double))after)(c,s,d,t);}
static id next(CAMetalLayer *layer,SEL s){
 if(layer.displaySyncEnabled)layer.displaySyncEnabled=NO;
 if(layer.framebufferOnly)layer.framebufferOnly=NO;
 id ret=((id(*)(id,SEL))nextD)(layer,s);
 static int nxt=0;if(++nxt%120==0)fprintf(journal,"next %d rec %d\n",nxt,(int)record.load());
 if(record)latest=ret;
 return ret;
}
static IMP hook(Class c,SEL s,IMP imp){
 Method m=class_getInstanceMethod(c,s);return m?method_setImplementation(m,imp):nullptr;
}
__attribute__((constructor)) static void setup(){
 if(!getenv("ASTRA_PIPE"))return;
 @autoreleasepool {
 NSString* dir=[NSString stringWithUTF8String:getenv("ASTRA_DIR")];
 auto openFile=[&](NSString* name){return fopen([[dir stringByAppendingPathComponent:name] fileSystemRepresentation],"wb");};
 journal=openFile(@"report");setbuf(journal,NULL);
 sound=openFile(@"sound.raw");setbuf(sound,NULL);
 ctl=atoi(getenv("ASTRA_PIPE"));video=atoi(getenv("ASTRA_VIDEO"));
 FILE *fp=openFile(@"input.bin");auto cb=tick;fwrite(&cb,8,1,fp);fclose(fp);
 id device=MTLCreateSystemDefaultDevice();
 id buffer=[[device newCommandQueue] commandBuffer];
 Class c=[buffer class];
 fprintf(journal,"Metal %s\n",class_getName(c));
 commitD=hook(c,@selector(commit),(IMP)commit);
 pres=hook(c,@selector(presentDrawable:),(IMP)show);
 at=hook(c,@selector(presentDrawable:atTime:),(IMP)showAt);
 after=hook(c,@selector(presentDrawable:afterMinimumDuration:),(IMP)showAfter);
 nextD=hook([CAMetalLayer class],@selector(nextDrawable),(IMP)next);
 }
}
