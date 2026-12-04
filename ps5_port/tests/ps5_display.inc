// StarFox PS5 Recomp - AngelsBR Edition. GPL-3.0-or-later.
// Standalone WSI diagnostic. VK_KHR_display approach informed by dkb-ps5-recomp
// ps5/dkb_display_ps5.c (GPL-3.0-or-later). No game data.
#include <cstring>
extern "C" int32_t sceSystemServiceHideSplashScreen(void);
static int display_test() {
    // One frame; retain all WSI objects until the user closes the application.
    // No CRT exit or automatic WSI teardown in this diagnostic.
    log_line("BEGIN DISPLAY WSI (separate instance)\n");
#define G(f) auto f=reinterpret_cast<PFN_##f>(vk_icdGetInstanceProcAddr(VK_NULL_HANDLE,#f)); if(!f){log_line("FAIL missing %s\n",#f);return 40;}
    G(vkEnumerateInstanceExtensionProperties) G(vkCreateInstance)
#undef G
#define R(call) do { log_line("BEGIN %s\n",#call); VkResult vr=(call); log_line("%s=%d\n",#call,int(vr)); if(vr!=VK_SUCCESS)return 41; } while(0)
#define C(cond,msg) do { if(!(cond)){ log_line("FAIL: %s\n",msg); return 42; } } while(0)
    uint32_t ne=0; R(vkEnumerateInstanceExtensionProperties(nullptr,&ne,nullptr));
    C(ne>0 && ne<=256,"invalid instance extension count"); VkExtensionProperties ex[256]{};
    R(vkEnumerateInstanceExtensionProperties(nullptr,&ne,ex));
    auto has=[](const VkExtensionProperties* p,uint32_t n,const char* name){for(uint32_t i=0;i<n;i++)if(!std::strcmp(p[i].extensionName,name))return true;return false;};
    const char* ie[]={VK_KHR_SURFACE_EXTENSION_NAME,VK_KHR_DISPLAY_EXTENSION_NAME};
    for(auto e:ie){bool ok=has(ex,ne,e);log_line("instance extension %s=%s\n",e,ok?"YES":"NO");C(ok,e);}
    VkApplicationInfo app{};app.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO;app.pApplicationName="StarFox PS5 Display Diagnostic";app.apiVersion=VK_API_VERSION_1_1;
    VkInstanceCreateInfo ic{};ic.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;ic.pApplicationInfo=&app;ic.enabledExtensionCount=2;ic.ppEnabledExtensionNames=ie;
    VkInstance inst{};R(vkCreateInstance(&ic,nullptr,&inst));
#define I(f) auto f=reinterpret_cast<PFN_##f>(vk_icdGetInstanceProcAddr(inst,#f)); if(!f){log_line("FAIL missing %s\n",#f);return 43;}
    I(vkEnumeratePhysicalDevices) I(vkGetPhysicalDeviceDisplayPropertiesKHR) I(vkGetDisplayModePropertiesKHR) I(vkGetPhysicalDeviceDisplayPlanePropertiesKHR) I(vkGetDisplayPlaneSupportedDisplaysKHR) I(vkGetDisplayPlaneCapabilitiesKHR) I(vkCreateDisplayPlaneSurfaceKHR)
    I(vkGetPhysicalDeviceQueueFamilyProperties) I(vkGetPhysicalDeviceSurfaceSupportKHR) I(vkGetPhysicalDeviceSurfaceCapabilitiesKHR) I(vkGetPhysicalDeviceSurfaceFormatsKHR) I(vkGetPhysicalDeviceSurfacePresentModesKHR) I(vkEnumerateDeviceExtensionProperties) I(vkCreateDevice) I(vkGetDeviceProcAddr)
#undef I
    uint32_t n=0;R(vkEnumeratePhysicalDevices(inst,&n,nullptr));C(n>0&&n<=16,"no GPU / invalid count");VkPhysicalDevice gpus[16]{};R(vkEnumeratePhysicalDevices(inst,&n,gpus));auto gpu=gpus[0];
    n=0;R(vkGetPhysicalDeviceDisplayPropertiesKHR(gpu,&n,nullptr));C(n>0&&n<=32,"no display / invalid count");VkDisplayPropertiesKHR displays[32]{};R(vkGetPhysicalDeviceDisplayPropertiesKHR(gpu,&n,displays));auto display=displays[0];
    log_line("DISPLAY: %s resolution=%ux%u\n",display.displayName?display.displayName:"(unnamed)",display.physicalResolution.width,display.physicalResolution.height);
    n=0;R(vkGetDisplayModePropertiesKHR(gpu,display.display,&n,nullptr));C(n>0&&n<=128,"no display mode / invalid count");VkDisplayModePropertiesKHR modes[128]{};R(vkGetDisplayModePropertiesKHR(gpu,display.display,&n,modes));
    uint32_t pick=0;int best=-1;for(uint32_t i=0;i<n;i++){auto p=modes[i].parameters;log_line("mode[%u]=%ux%u @ %u mHz\n",i,p.visibleRegion.width,p.visibleRegion.height,p.refreshRate);int score=(p.visibleRegion.width==1920&&p.visibleRegion.height==1080?100:0)+(p.refreshRate>=59000&&p.refreshRate<=61000?20:0);if(score>best){best=score;pick=i;}}
    auto mode=modes[pick]; auto extent=mode.parameters.visibleRegion;
    log_line("SELECTED mode=%u %ux%u @ %u mHz\n",pick,extent.width,extent.height,mode.parameters.refreshRate);
    n=0;R(vkGetPhysicalDeviceDisplayPlanePropertiesKHR(gpu,&n,nullptr));C(n>0&&n<=64,"no display plane / invalid count");VkDisplayPlanePropertiesKHR planes[64]{};R(vkGetPhysicalDeviceDisplayPlanePropertiesKHR(gpu,&n,planes));
    uint32_t plane=UINT32_MAX;int plane_score=-1;VkDisplayPlaneAlphaFlagBitsKHR alpha=VK_DISPLAY_PLANE_ALPHA_OPAQUE_BIT_KHR;
    for(uint32_t i=0;i<n;i++){
        if(planes[i].currentDisplay&&planes[i].currentDisplay!=display.display)continue;
        uint32_t k=0;R(vkGetDisplayPlaneSupportedDisplaysKHR(gpu,i,&k,nullptr));if(!k||k>32)continue;VkDisplayKHR sup[32]{};R(vkGetDisplayPlaneSupportedDisplaysKHR(gpu,i,&k,sup));bool supported=false;for(uint32_t j=0;j<k;j++)if(sup[j]==display.display)supported=true;if(!supported)continue;
        VkDisplayPlaneCapabilitiesKHR pc{};R(vkGetDisplayPlaneCapabilitiesKHR(gpu,mode.displayMode,i,&pc));
        if(!(pc.supportedAlpha&VK_DISPLAY_PLANE_ALPHA_OPAQUE_BIT_KHR))continue;
        int score=planes[i].currentDisplay==display.display?2:1;if(score>plane_score){plane=i;plane_score=score;}
    }
    C(plane!=UINT32_MAX,"no compatible opaque display plane");C(display.supportedTransforms&VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR,"identity transform unavailable");
    log_line("SELECTED plane=%u stack=%u\n",plane,planes[plane].currentStackIndex);
    VkDisplaySurfaceCreateInfoKHR sci{};sci.sType=VK_STRUCTURE_TYPE_DISPLAY_SURFACE_CREATE_INFO_KHR;sci.displayMode=mode.displayMode;sci.planeIndex=plane;sci.planeStackIndex=planes[plane].currentStackIndex;sci.transform=VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR;sci.globalAlpha=1;sci.alphaMode=alpha;sci.imageExtent=extent;
    VkSurfaceKHR surface{};R(vkCreateDisplayPlaneSurfaceKHR(inst,&sci,nullptr,&surface));
    n=0;vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,nullptr);C(n>0&&n<=64,"invalid queue count");VkQueueFamilyProperties qprops[64]{};vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,qprops);uint32_t family=UINT32_MAX;
    for(uint32_t i=0;i<n;i++){if(!qprops[i].queueCount||!(qprops[i].queueFlags&VK_QUEUE_GRAPHICS_BIT))continue;VkBool32 supported=0;R(vkGetPhysicalDeviceSurfaceSupportKHR(gpu,i,surface,&supported));if(supported){family=i;break;}}
    C(family!=UINT32_MAX,"no graphics/present queue");log_line("DISPLAY queue=%u\n",family);
    n=0;R(vkEnumerateDeviceExtensionProperties(gpu,nullptr,&n,nullptr));C(n>0&&n<=256,"invalid device extension count");R(vkEnumerateDeviceExtensionProperties(gpu,nullptr,&n,ex));C(has(ex,n,VK_KHR_SWAPCHAIN_EXTENSION_NAME),"VK_KHR_swapchain missing");
    VkSurfaceCapabilitiesKHR caps{};R(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(gpu,surface,&caps));C(caps.supportedUsageFlags&VK_IMAGE_USAGE_TRANSFER_DST_BIT,"swapchain lacks transfer destination usage");
    if(caps.currentExtent.width!=UINT32_MAX)extent=caps.currentExtent;C(extent.width&&extent.height&&extent.width>=caps.minImageExtent.width&&extent.width<=caps.maxImageExtent.width&&extent.height>=caps.minImageExtent.height&&extent.height<=caps.maxImageExtent.height,"invalid swapchain extent");
    n=0;R(vkGetPhysicalDeviceSurfaceFormatsKHR(gpu,surface,&n,nullptr));C(n>0&&n<=128,"invalid surface format count");VkSurfaceFormatKHR fmts[128]{};R(vkGetPhysicalDeviceSurfaceFormatsKHR(gpu,surface,&n,fmts));VkSurfaceFormatKHR fmt{};bool found=false;
    for(uint32_t i=0;i<n;i++){log_line("surface format[%u]=%d colorspace=%d\n",i,int(fmts[i].format),int(fmts[i].colorSpace));if(!found&&fmts[i].colorSpace==VK_COLOR_SPACE_SRGB_NONLINEAR_KHR&&(fmts[i].format==VK_FORMAT_B8G8R8A8_UNORM||fmts[i].format==VK_FORMAT_R8G8B8A8_UNORM||fmts[i].format==VK_FORMAT_B8G8R8A8_SRGB||fmts[i].format==VK_FORMAT_R8G8B8A8_SRGB||fmts[i].format==VK_FORMAT_UNDEFINED)){fmt=fmts[i];if(fmt.format==VK_FORMAT_UNDEFINED)fmt.format=VK_FORMAT_B8G8R8A8_UNORM;found=true;}}
    C(found,"no supported SDR RGBA/BGRA format");
    n=0;R(vkGetPhysicalDeviceSurfacePresentModesKHR(gpu,surface,&n,nullptr));C(n>0&&n<=64,"invalid present mode count");VkPresentModeKHR pm[64]{};R(vkGetPhysicalDeviceSurfacePresentModesKHR(gpu,surface,&n,pm));bool fifo=false;for(uint32_t i=0;i<n;i++)if(pm[i]==VK_PRESENT_MODE_FIFO_KHR)fifo=true;C(fifo,"FIFO present unsupported");
    C(caps.supportedCompositeAlpha&VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR,"opaque composite unavailable");
    float priority=1;VkDeviceQueueCreateInfo qi{};qi.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;qi.queueFamilyIndex=family;qi.queueCount=1;qi.pQueuePriorities=&priority;
    const char* de[]={VK_KHR_SWAPCHAIN_EXTENSION_NAME};VkDeviceCreateInfo di{};di.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;di.queueCreateInfoCount=1;di.pQueueCreateInfos=&qi;di.enabledExtensionCount=1;di.ppEnabledExtensionNames=de;
    VkDevice dev{};R(vkCreateDevice(gpu,&di,nullptr,&dev));
#define D(f) auto f=reinterpret_cast<PFN_##f>(vkGetDeviceProcAddr(dev,#f));if(!f){log_line("FAIL missing %s\n",#f);return 44;}
    D(vkGetDeviceQueue) D(vkCreateSwapchainKHR) D(vkGetSwapchainImagesKHR) D(vkCreateFence) D(vkAcquireNextImageKHR) D(vkWaitForFences) D(vkCreateSemaphore) D(vkCreateCommandPool) D(vkAllocateCommandBuffers) D(vkBeginCommandBuffer) D(vkCmdPipelineBarrier) D(vkCmdClearColorImage) D(vkEndCommandBuffer) D(vkQueueSubmit) D(vkQueuePresentKHR)
#undef D
    VkQueue queue{};vkGetDeviceQueue(dev,family,0,&queue);C(queue,"null display queue");
    uint32_t count=caps.minImageCount+1;if(caps.maxImageCount&&count>caps.maxImageCount)count=caps.maxImageCount;
    VkSwapchainCreateInfoKHR sc{};sc.sType=VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR;sc.surface=surface;sc.minImageCount=count;sc.imageFormat=fmt.format;sc.imageColorSpace=fmt.colorSpace;sc.imageExtent=extent;sc.imageArrayLayers=1;sc.imageUsage=VK_IMAGE_USAGE_TRANSFER_DST_BIT;sc.imageSharingMode=VK_SHARING_MODE_EXCLUSIVE;sc.preTransform=caps.currentTransform;sc.compositeAlpha=VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;sc.presentMode=VK_PRESENT_MODE_FIFO_KHR;sc.clipped=VK_TRUE;
    log_line("SWAPCHAIN %ux%u images=%u format=%d\n",extent.width,extent.height,count,int(fmt.format));VkSwapchainKHR swap{};R(vkCreateSwapchainKHR(dev,&sc,nullptr,&swap));
    n=0;R(vkGetSwapchainImagesKHR(dev,swap,&n,nullptr));C(n>0&&n<=32,"invalid swapchain image count");VkImage images[32]{};R(vkGetSwapchainImagesKHR(dev,swap,&n,images));
    VkFenceCreateInfo fi{};fi.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;VkFence acquire{},complete{};R(vkCreateFence(dev,&fi,nullptr,&acquire));R(vkCreateFence(dev,&fi,nullptr,&complete));
    uint32_t index=0;log_line("BEGIN acquire (5 seconds)\n");VkResult ar=vkAcquireNextImageKHR(dev,swap,5000000000ull,VK_NULL_HANDLE,acquire,&index);log_line("vkAcquireNextImageKHR=%d index=%u\n",int(ar),index);C((ar==VK_SUCCESS||ar==VK_SUBOPTIMAL_KHR)&&index<n,"acquire failed");R(vkWaitForFences(dev,1,&acquire,VK_TRUE,5000000000ull));
    VkSemaphoreCreateInfo se{};se.sType=VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO;VkSemaphore ready{};R(vkCreateSemaphore(dev,&se,nullptr,&ready));
    VkCommandPoolCreateInfo pci{};pci.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO;pci.queueFamilyIndex=family;VkCommandPool pool{};R(vkCreateCommandPool(dev,&pci,nullptr,&pool));
    VkCommandBufferAllocateInfo ca{};ca.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO;ca.commandPool=pool;ca.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ca.commandBufferCount=1;VkCommandBuffer cmd{};R(vkAllocateCommandBuffers(dev,&ca,&cmd));VkCommandBufferBeginInfo bi{};bi.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO;bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;R(vkBeginCommandBuffer(cmd,&bi));
    VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};VkImageMemoryBarrier b{};b.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER;b.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED;b.newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;b.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;b.image=images[index];b.subresourceRange=range;
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&b);VkClearColorValue color{};color.float32[0]=1;color.float32[2]=1;color.float32[3]=1;vkCmdClearColorImage(cmd,images[index],VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,&color,1,&range);
    b.oldLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;b.newLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;b.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;b.dstAccessMask=0;vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,nullptr,0,nullptr,1,&b);R(vkEndCommandBuffer(cmd));
    VkSubmitInfo si{};si.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO;si.commandBufferCount=1;si.pCommandBuffers=&cmd;si.signalSemaphoreCount=1;si.pSignalSemaphores=&ready;R(vkQueueSubmit(queue,1,&si,complete));R(vkWaitForFences(dev,1,&complete,VK_TRUE,5000000000ull));
    VkPresentInfoKHR pi{};pi.sType=VK_STRUCTURE_TYPE_PRESENT_INFO_KHR;pi.waitSemaphoreCount=1;pi.pWaitSemaphores=&ready;pi.swapchainCount=1;pi.pSwapchains=&swap;pi.pImageIndices=&index;
    log_line("BEGIN vkQueuePresentKHR\n");VkResult pr=vkQueuePresentKHR(queue,&pi);log_line("vkQueuePresentKHR=%d\n",int(pr));C(pr==VK_SUCCESS||pr==VK_SUBOPTIMAL_KHR,"present failed");
    log_line("PASS: magenta frame submitted for presentation; TV visibility not yet verified\n");
    // Splash is deliberately isolated after the present result is persisted.
    log_line("BEGIN sceSystemServiceHideSplashScreen\n");int32_t splash=sceSystemServiceHideSplashScreen();log_line("sceSystemServiceHideSplashScreen=%d\n",int(splash));
    log_line("DISPLAY HOLD: leave WSI live; close manually from PS5 menu\n");
    return splash==0?0:45;
#undef R
#undef C
}
