// Native PS5 adapter. Pad sample ABI and button numbering from the supplied
// PS5 Vulkan Template (Mihawk, 2026, MIT); preserve original Star Fox bindings.
#include "gfx.h"
#include "settings.h"
#include "menu.h"
#include "plat_linux.h"
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <mutex>
extern "C" {
int sceUserServiceInitialize(const void*);
int sceUserServiceGetInitialUser(int32_t*);
int scePadInit();
int scePadOpen(int32_t,int32_t,int32_t,const void*);
int scePadGetHandle(int32_t,int32_t,int32_t);
int scePadRead(int32_t,void*,int32_t);
int scePadSetVibrationMode(int32_t,int32_t);
int scePadSetVibration(int32_t,const void*);
}
namespace hos {
namespace {
struct PadSample {
    uint32_t buttons;
    uint8_t lx,ly,rx,ry,l2,r2,reserved[66];
    int32_t connected;
    uint64_t timestamp_us;
    uint8_t extension[16],connected_count,remaining[15];
};
static_assert(sizeof(PadSample)==120 && offsetof(PadSample,connected)==76 && offsetof(PadSample,timestamp_us)==80);
std::mutex pad_lock;
int handle=-1;
uint64_t next_retry=0;
bool initialized=false, vibration_ready=false;
float vibration[2][2]{};
uint64_t last_rumble=0;
uint8_t last_motors[2]{};
PadSample sample{};
uint64_t buttons[16]={1ull<<0,1ull<<1,1ull<<2,1ull<<3,1ull<<6,1ull<<7,1ull<<8,1ull<<9,1ull<<10,1ull<<11,1ull<<4,1ull<<5,1ull<<13,1ull<<15,1ull<<12,1ull<<14};
void open_pad(uint64_t now) {
    if (handle>=0 || now<next_retry) return;
    next_retry=now+1000;
    if (!initialized) { sceUserServiceInitialize(nullptr); if (scePadInit()<0) return; initialized=true; }
    int32_t user=-1;
    if (sceUserServiceGetInitialUser(&user)<0 || user<0) return;
    handle=scePadOpen(user,0,0,nullptr);
    if(handle<0) handle=scePadGetHandle(user,0,0);
    if(handle>=0) {
        vibration_ready=scePadSetVibrationMode(handle,2)>=0;
        HLOG("input","PS5 native pad opened (handle=%d, vibration=%d)",handle,(int)vibration_ready);
    }
}
int32_t axis(uint8_t a,bool invert) {
    int32_t x=(int(a)-128)*32767/127;
    if(invert) x=-x;
    if(std::abs(x)<3932) return 0;
    return std::clamp(x,-32767,32767);
}
uint64_t directions(int32_t x,int32_t y,unsigned base) {
    return ((x<-16383?1ull:0)|(y>16383?2ull:0)|(x>16383?4ull:0)|(y<-16383?8ull:0))<<base;
}
float amplitude(float a){return std::isfinite(a)?std::clamp(a,0.f,1.f):0.f;}
}
unsigned host_modifiers_held(){return 0;}
void host_set_vibration(int side,float low,float,float high,float){
    if(side<0||side>1)return;
    std::lock_guard<std::mutex> lock(pad_lock);
    vibration[side][0]=amplitude(low); vibration[side][1]=amplitude(high);
}
HostPad host_poll_input(){
    HostPad p{}; uint32_t raw=0;
    const auto now=GetTickCount64();
    {
        std::lock_guard<std::mutex> lock(pad_lock);
        open_pad(now);
        if(handle>=0){
            PadSample samples[64]{};
            int n=scePadRead(handle,samples,64);
            if(n<0) { sample={}; }
            else if(n>0) sample=samples[std::min(n,64)-1];
            p.xinput=sample.connected!=0;
            if(p.xinput && !(sample.buttons&0x80000000u)){
                auto bit=[&](int e,bool on){if(on)raw|=1u<<e;};
                auto b=[&](int e,uint32_t mask){bit(e,(sample.buttons&mask)!=0);};
                b(Settings::P_SUD,0x4000);b(Settings::P_EST,0x2000);b(Settings::P_OUEST,0x8000);b(Settings::P_NORD,0x1000);
                b(Settings::P_START,8);b(Settings::P_BACK,0x100000);b(Settings::P_PAVE,0x100000);
                b(Settings::P_STICK_G,2);b(Settings::P_STICK_D,4);b(Settings::P_EPAULE_G,0x400);b(Settings::P_EPAULE_D,0x800);
                b(Settings::P_HAUT,0x10);b(Settings::P_DROITE,0x20);b(Settings::P_BAS,0x40);b(Settings::P_GAUCHE,0x80);
                bit(Settings::P_GACHETTE_G,sample.l2>30);bit(Settings::P_GACHETTE_D,sample.r2>30);
                for(int i=0;i<Settings::PAD_NB;i++)if(settings().pad[i]<Settings::P_NB && (raw&(1u<<settings().pad[i])))p.buttons|=buttons[i];
                p.lx=axis(sample.lx,false);p.ly=axis(sample.ly,true);p.rx=axis(sample.rx,false);p.ry=axis(sample.ry,true);
            }
        }
    }
    menu::manette(raw,p.lx,p.ly);
    bool masked=menu::masquer((p.buttons&0xffff)==0);
    if(masked){bool connected=p.xinput;p={};p.xinput=connected;}
    {
        std::lock_guard<std::mutex> lock(pad_lock);
        if(handle>=0&&vibration_ready&&now-last_rumble>=16){
            const bool active=p.xinput&&!masked&&!menu::ouvert()&&!(sample.buttons&0x80000000u);
            uint8_t motors[2]={(uint8_t)(active?255*std::max(vibration[0][0],vibration[1][0]):0),(uint8_t)(active?255*std::max(vibration[0][1],vibration[1][1]):0)};
            if(motors[0]!=last_motors[0]||motors[1]!=last_motors[1]){
                if(scePadSetVibration(handle,motors)>=0){last_motors[0]=motors[0];last_motors[1]=motors[1];}
            }
            last_rumble=now;
        }
    }
    p.buttons|=directions(p.lx,p.ly,16)|directions(p.rx,p.ry,20);
    return p;
}
}
