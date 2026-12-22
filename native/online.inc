#include <cmath>
#include <sys/socket.h>
Fn late0;
P saviour=nullptr;
bool nextTrial=false,waiting=false;
void observe(P s,P info){
 saviour=s;late0(s,info);
 if(!nextTrial)return;
 nextTrial=false;
 static FILE *jobs=fopen("sections.bin","rb");
 if(!jobs)_Exit(8);
 int size;
 if(!fread(&size,4,1,jobs))_Exit(0);
 char16_t xml[8192];
 if(size<=0||size>=16384||!fread(xml,size,1,jobs))_Exit(7);
 API(string_new_utf16,P,char16_t*,int);API(object_new,P,P);API(method_get_class,P,P);
 P reader=object_new(method_get_class(methods.at("StringReader..ctor/1")));
 fn<void(*)(P,P,P)>("StringReader..ctor/1")(reader,string_new_utf16(xml,size/2),nullptr);
 P save=fn<P(*)(P,P,P)>("decode")(*(P*)((char*)s+0x98),reader,nullptr);
 if(!save||!fn<bool(*)(P,P,P)>("Saviour.Load/1")(s,save,nullptr))_Exit(9);
 FILE *loads=fopen("initializations.events","a");
 if(loads){fprintf(loads,"%.6f\n",fn<float(*)(P)>("Time.get_time/0")(nullptr));fclose(loads);}

 waiting=true;
}
void snapshot(int frame){
 char* s=(char*)saviour;
 if(!s||!*(P*)(s+0x98)||*(P*)(s+0xb0))return;
 P old=*(P*)(s+0xc8);
 fn<void(*)(P,bool,bool,P)>("Saviour.CaptureSaveGameNow/2")(s,false,true,nullptr);
 char* str=*(char**)(s+0xc8);
 if(!str||str==old)return;
 int len=*(int*)(str+16);
 if(len<256||len>8096)return;
 char path[80];snprintf(path,sizeof(path),"decision%d.xml",frame);
 FILE* out=fopen(path,"wb");if(out){fwrite(str+20,2,len,out);fclose(out);}
}
void online(P self,P info){
 static int t=0,fd=atoi(getenv("POLICY_FD"));
 static V prev{},prevH{},last{};
 char* b=(char*)self;
 if(++t%120==1)fn<void(*)(float,P)>("Time.set_timeScale/1")(48,nullptr);
 if(t==3600)nextTrial=true;
 if(t<=3600||nextTrial||!b[0xb2]||(waiting&&(b[0x118]||b[0x119]||b[0x90]))){
  *(V*)(b+0x70)={};fixed(self,info);return;
 }
 if(waiting){prev={};prevH={};last={};waiting=false;}
 auto tr=fn<P(*)(P,P)>("Component.get_transform/0")(self,nullptr);
 auto pos=fn<V3(*)(P,P)>("Transform.get_position/0");
 auto p=pos(tr,nullptr);
 auto h=pos(*(P*)(b+0x30),nullptr);
 auto c=fn<V(*)(P,P)>("Rigidbody2D.get_position/0")(*(P*)(b+0x68),nullptr);
 auto cv=fn<V(*)(P,P)>("Rigidbody2D.get_linearVelocity/0")(*(P*)(b+0x68),nullptr);
 auto sj=*(P*)(b+0x28);
 auto get=[&](const char* k,float fallback){return methods.count(k)?fn<float(*)(P,P)>(k)(sj,nullptr):fallback;};
 float z[32]={p.x,p.y,h.x,h.y,c.x,c.y,0,0,fn<float(*)(P)>("Time.get_time/0")(nullptr),fn<float(*)(P)>("Time.get_fixedDeltaTime/0")(nullptr)};
 z[10]=sawCredits;
 z[18]=get("SliderJoint2D.get_jointTranslation/0",.768f*hypotf(h.x-p.x,h.y-p.y)-1.83f);
 z[19]=get("SliderJoint2D.get_jointSpeed/0",0);
 z[21]=cv.x;z[22]=cv.y;
 int reset=b[0x90];memcpy(z+23,&reset,4);
 if(prev.x||prev.y){
  z[24]=(p.x-prev.x)*120;z[25]=(p.y-prev.y)*120;
  z[28]=(h.x-prevH.x)*120;z[29]=(h.y-prevH.y)*120;
 }
 prev={p.x,p.y};prevH={h.x,h.y};
 char *hc=*(char**)(b+0xd0);
 if(hc){
  P points=*(P*)(hc+0x28);
  if(points){
   API(object_get_class,P,P);API(class_get_method_from_name,P,P,const char*,int);
   static P count=class_get_method_from_name(object_get_class(points),"get_Count",0);
   if(count){int n=((int(*)(P,P))*(P*)count)(points,count);memcpy(z+14,&n,4);}
  }
 }
 struct{V a;int frame;} reply;
 if(send(fd,z,sizeof(z),MSG_NOSIGNAL)!=sizeof(z)||recv(fd,&reply,sizeof(reply),MSG_WAITALL)!=sizeof(reply))_Exit(0);
 if(reply.frame==-2)nextTrial=true;
 V a=reply.a;if(reply.frame>=0)snapshot(reply.frame);
 if(!(fabs(a.x)<=5&&fabs(a.y)<=5))_Exit(7);
 *(V*)(b+0x100)=last;*(V*)(b+0x70)=a;last=a;
 fixed(self,info);
}
