#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <unistd.h>
#include <thread>
#include <string>
#include <map>
using P=void*;
extern int PlayerMain(int,char**);
P lib;
#define API(name,T,...) auto name=(T(*)(__VA_ARGS__))dlsym(lib,"il2cpp_" #name)
std::map<std::string,P> methods;
#include "tick.inc"
void lab(){
 while(!(lib=dlopen("GameAssembly.so",RTLD_NOW|RTLD_NOLOAD)))usleep(10000);
 usleep(1500000);
 API(image_get_name,const char*,P);API(domain_get,P);API(thread_attach,P,P);API(domain_get_assemblies,P*,P,size_t*);
 API(assembly_get_image,P,P);API(image_get_class_count,size_t,P);API(image_get_class,P,P,size_t);
 API(class_get_name,const char*,P);API(class_get_methods,P,P,P*);API(method_get_name,const char*,P);
 API(class_get_fields,P,P,P*);API(field_get_name,const char*,P);API(field_get_offset,size_t,P);
 API(method_get_param_count,unsigned,P);
 P domain=domain_get();P thread=thread_attach(domain);
 size_t n=0;auto as=domain_get_assemblies(domain,&n);
 FILE *out=fopen("methods","w");
 for(size_t i=0;i<n;i++){
  P img=assembly_get_image(as[i]);
  for(size_t j=0;j<image_get_class_count(img);j++){
   P c=image_get_class(img,j);std::string s=class_get_name(c);
   if(strncmp(image_get_name(img),"Assembly-CSharp",15)&&s!="AsyncOperation"&&s!="StringReader"&&s!="XmlSerializer"&&s!="PlayerControl"&&s!="Saviour"&&s!="SliderJoint2D"&&s!="Time"&&s!="Transform"&&s!="Component"&&s!="Rigidbody2D"&&s!="SceneManager"&&s!="Object"&&s!="Physics2D"&&s.find("Menu")==std::string::npos)continue;
   P it=nullptr;
   while(P m=class_get_methods(c,&it)){
    std::string key=s+"."+method_get_name(m)+"/"+std::to_string(method_get_param_count(m));
    methods[key]=m;
    if(s=="XmlSerializer" && key=="XmlSerializer.Deserialize/1"){
     API(method_get_param,P,P,unsigned);API(type_get_name,char*,P);
     if(!strcmp(type_get_name(method_get_param(m,0)),"System.IO.TextReader"))methods["decode"]=m;
    }
    fprintf(out,"%s %lx\n",key.c_str(),(char*)*(P*)m-(char*)*(P*)lib);
   }
   it=nullptr;while(P f=class_get_fields(c,&it))fprintf(out,"%s:%s %zx\n",s.c_str(),field_get_name(f),field_get_offset(f));
  }
 }
 fclose(out);install();API(thread_detach,void,P);thread_detach(thread);
}
int main(int argc,char**argv){std::thread(lab).detach();return PlayerMain(argc,argv);}
