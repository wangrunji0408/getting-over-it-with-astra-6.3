struct V {float x,y;};
struct V3 {float x,y,z;};
using Fn=void(*)(P,P);
Fn update,fixed;
template<typename T>T fn(const char* key){return (T)*(P*)methods.at(key);}
void menu(P self,P info){
 update(self,info);
 static int t=0;
 char *b=(char*)self;
 P async=*(P*)(b+0x30);
 if(!t && async && *(float*)(b+0x20)>.85){

  API(resolve_icall,P,const char*);
  auto capture=(void(*)(float))resolve_icall("UnityEngine.Time::set_captureDeltaTime");
  if(!capture)_Exit(27);
  capture(1.f/120.f);
  float now=fn<float(*)(P)>("Time.get_time/0")(nullptr);
  if(now<8.0005f)return;
  t++;
  fprintf(stderr,"lab start %.8f\n",now);
  fn<Fn>("Loader.StartGame/0")(self,nullptr);
  fn<void(*)(P,bool,P)>("AsyncOperation.set_allowSceneActivation/1")(async,true,nullptr);
 }
}
Fn gravityFixed;
Fn teleLate;
void recordTeleport(P self,P info){
 const char *b=(const char*)self;
 bool before=b[0x30];
 teleLate(self,info);
 if(before && !b[0x30]){
  FILE *out=fopen("teleport.events","a");
  if(out){fprintf(out,"%.6f\n",fn<float(*)(P)>("Time.get_time/0")(nullptr));fclose(out);}
 }
}
bool sawCredits=false;
void readGravity(P self,P info){
 gravityFixed(self,info);
 bool current=*((unsigned char*)self+0x40)!=0;
 if(current!=sawCredits){
  FILE *out=fopen("credits.events","a");
  if(out){fprintf(out,"%.6f %d\n",fn<float(*)(P)>("Time.get_time/0")(nullptr),int(current));fclose(out);}
  sawCredits=current;
 }
}
#include "online.inc"
void install(){
 auto bind=[](const char*k,Fn &orig,Fn f){
  Fn* m=(Fn*)methods.at(k);
  orig=m[0];if(m[1]==orig)m[1]=f;m[0]=f;
 };
 bind("PlayerControl.FixedUpdate/0",fixed,online);
 bind("Saviour.LateUpdate/0",late0,observe);
 bind("Loader.Update/0",update,menu);
 bind("GravityControl.FixedUpdate/0",gravityFixed,readGravity);
 bind("Teleporter.LateUpdate/0",teleLate,recordTeleport);
}
