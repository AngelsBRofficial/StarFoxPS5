// AngelsBR: candidate native display backend, based on V0.0.4 WSI diagnostic.
// GPL-3.0. No SDL, no process exit. Not yet integrated with the complete renderer.
#include "os/gfx.h"
#include "os/menu.h"
#include "os/plat_linux.h"
#include <vulkan/vulkan.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <vector>
namespace hos {
namespace {
std::atomic<int> width{1920}, height{1080};
std::atomic<bool> opened{false};
std::atomic<double> fps{0};
std::chrono::steady_clock::time_point last_frame{}, fps_start{};
uint64_t fps_frame=0;
}
void gfx_open_window(int w,int h) { (void)w; (void)h; opened=true; }
void* gfx_window_handle() { return opened ? static_cast<void*>(&opened) : nullptr; }
bool gfx_window_focused() { return opened; }
void gfx_window_pixels(int* w,int* h) { *w=width; *h=height; }
void gfx_screen_size(int* w,int* h) { gfx_window_pixels(w,h); }
void gfx_status(const char* text) { HLOG("ps5display", "%s",text?text:""); }
void gfx_boucle_principale(bool (*done)(void*),void* arg) { while(!done(arg)) sceKernelUsleep(10000); }
bool gfx_vk_extensions(std::vector<const char*>& ext) { ext.push_back(VK_KHR_SURFACE_EXTENSION_NAME); ext.push_back(VK_KHR_DISPLAY_EXTENSION_NAME); return true; }
bool gfx_vk_surface(void* instance,void* getproc,uint64_t* surface) {
    if(!instance || !getproc || !surface) return false;
    *surface=0;
    auto inst=static_cast<VkInstance>(instance); auto gipa=reinterpret_cast<PFN_vkGetInstanceProcAddr>(getproc);
#define GET(n) auto n=reinterpret_cast<PFN_##n>(gipa(inst,#n)); if(!n) return false
    GET(vkEnumeratePhysicalDevices); GET(vkGetPhysicalDeviceDisplayPropertiesKHR); GET(vkGetDisplayModePropertiesKHR);
    GET(vkGetPhysicalDeviceDisplayPlanePropertiesKHR); GET(vkGetDisplayPlaneSupportedDisplaysKHR);
    GET(vkGetDisplayPlaneCapabilitiesKHR); GET(vkCreateDisplayPlaneSurfaceKHR);
#undef GET
    uint32_t n=0; if(vkEnumeratePhysicalDevices(inst,&n,nullptr)!=VK_SUCCESS || n!=1) return false;
    VkPhysicalDevice gpu{}; if(vkEnumeratePhysicalDevices(inst,&n,&gpu)!=VK_SUCCESS) return false;
    if(vkGetPhysicalDeviceDisplayPropertiesKHR(gpu,&n,nullptr)!=VK_SUCCESS || !n) return false;
    std::vector<VkDisplayPropertiesKHR> displays(n); if(vkGetPhysicalDeviceDisplayPropertiesKHR(gpu,&n,displays.data())!=VK_SUCCESS) return false;
    for(const auto& d:displays) {
        uint32_t k=0; if(vkGetDisplayModePropertiesKHR(gpu,d.display,&k,nullptr)!=VK_SUCCESS || !k) continue;
        std::vector<VkDisplayModePropertiesKHR> modes(k); if(vkGetDisplayModePropertiesKHR(gpu,d.display,&k,modes.data())!=VK_SUCCESS) continue;
        for(const auto& m:modes) {
            const auto e=m.parameters.visibleRegion;
            if(e.width!=1920 || e.height!=1080 || m.parameters.refreshRate<59000 || m.parameters.refreshRate>61000) continue;
            uint32_t p=0; if(vkGetPhysicalDeviceDisplayPlanePropertiesKHR(gpu,&p,nullptr)!=VK_SUCCESS || !p) continue;
            std::vector<VkDisplayPlanePropertiesKHR> planes(p); if(vkGetPhysicalDeviceDisplayPlanePropertiesKHR(gpu,&p,planes.data())!=VK_SUCCESS) continue;
            for(uint32_t i=0;i<p;++i) {
                if(planes[i].currentDisplay && planes[i].currentDisplay!=d.display) continue;
                uint32_t c=0; if(vkGetDisplayPlaneSupportedDisplaysKHR(gpu,i,&c,nullptr)!=VK_SUCCESS || !c) continue;
                std::vector<VkDisplayKHR> supported(c); if(vkGetDisplayPlaneSupportedDisplaysKHR(gpu,i,&c,supported.data())!=VK_SUCCESS) continue;
                if(std::find(supported.begin(),supported.end(),d.display)==supported.end()) continue;
                VkDisplayPlaneCapabilitiesKHR caps{}; if(vkGetDisplayPlaneCapabilitiesKHR(gpu,m.displayMode,i,&caps)!=VK_SUCCESS || !(caps.supportedAlpha&VK_DISPLAY_PLANE_ALPHA_OPAQUE_BIT_KHR)) continue;
                if(e.width<caps.minDstExtent.width || e.width>caps.maxDstExtent.width || e.height<caps.minDstExtent.height || e.height>caps.maxDstExtent.height) continue;
                if(e.width<caps.minSrcExtent.width || e.width>caps.maxSrcExtent.width || e.height<caps.minSrcExtent.height || e.height>caps.maxSrcExtent.height) continue;
                if(!(d.supportedTransforms&VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR)) continue;
                VkDisplaySurfaceCreateInfoKHR ci{VK_STRUCTURE_TYPE_DISPLAY_SURFACE_CREATE_INFO_KHR}; ci.displayMode=m.displayMode; ci.planeIndex=i; ci.planeStackIndex=planes[i].currentStackIndex; ci.transform=VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR; ci.globalAlpha=1; ci.alphaMode=VK_DISPLAY_PLANE_ALPHA_OPAQUE_BIT_KHR; ci.imageExtent=e;
                VkSurfaceKHR surf{}; VkResult r=vkCreateDisplayPlaneSurfaceKHR(inst,&ci,nullptr,&surf);
                HLOG("ps5display","surface result=%d %ux%u refresh=%u",(int)r,e.width,e.height,m.parameters.refreshRate);
                if(r==VK_SUCCESS) { *surface=(uint64_t)surf; width=e.width; height=e.height; return true; }
            }
        }
    }
    HLOG("ps5display","no compatible 1080p60 display plane"); return false;
}
void gfx_count_frame(uint64_t frame) {
    auto now=std::chrono::steady_clock::now();
    if(fps_start.time_since_epoch().count()==0 || frame<fps_frame) { fps_start=now; fps_frame=frame; }
    auto seconds=std::chrono::duration<double>(now-fps_start).count();
    if(seconds>=1.0) { fps=(frame-fps_frame)/seconds; fps_start=now; fps_frame=frame; }
}
void gfx_present(const float rgba[4],uint64_t frame) { (void)rgba; (void)frame; // no software fallback: never claim a displayed frame
    static bool logged=false; if(!logged) { HLOG("ps5display","software fallback unavailable; Vulkan renderer required"); logged=true; }
    sceKernelUsleep(16667);
}
namespace menu::hote {
std::string nom_touche(unsigned scancode) { return std::to_string(scancode); }
bool plein_ecran() { return true; }
void plein_ecran(bool) {} // console display fixed
void quitter() { HLOG("ps5display","close from console menu; automatic exit disabled"); }
bool souris(float*,float*) { return false; }
double images_par_seconde() { return fps; }
}
}
