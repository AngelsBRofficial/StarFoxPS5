// StarFox PS5 Recomp - AngelsBR Edition. GPL-3.0-or-later.
#include <cstdio>
#include <cstdint>
#include <cstdarg>
#include <sys/stat.h>
#include <unistd.h>
#include <ps5platform/klog.h>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
extern "C" int32_t sceKernelUsleep(uint32_t microseconds);
extern "C" PFN_vkVoidFunction vk_icdGetInstanceProcAddr(VkInstance, const char*);
static FILE* log_file;
static void log_line(const char* format, ...) {
    char text[1024]; va_list ap; va_start(ap,format);
    vsnprintf(text,sizeof(text),format,ap); va_end(ap);
    sceKernelDebugOutText(0,text);
    if(log_file) { fputs(text,log_file); fflush(log_file); }
}
int sf_report_line(const char* s) { log_line("%s\n",s); return 0; }
int sf_cpu_tests();
// GPU image transfer diagnostic; no presentation, no game data.
static int gpu_image_test(VkInstance inst, VkPhysicalDevice gpu) {
    log_line("BEGIN GPU offscreen clear/readback\n");
#define I(f) auto f=reinterpret_cast<PFN_##f>(vk_icdGetInstanceProcAddr(inst,#f)); if(!f){log_line("FAIL missing %s\n",#f);return 30;}
    I(vkGetPhysicalDeviceQueueFamilyProperties) I(vkGetPhysicalDeviceMemoryProperties) I(vkGetPhysicalDeviceFormatProperties) I(vkCreateDevice) I(vkGetDeviceProcAddr)
#undef I
    uint32_t n=0; vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,nullptr);
    if(!n || n>64) return 31;
    VkQueueFamilyProperties qs[64]{}; vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,qs);
    uint32_t family=UINT32_MAX; for(uint32_t i=0;i<n;++i) if(qs[i].queueCount && (qs[i].queueFlags&VK_QUEUE_GRAPHICS_BIT)){family=i;break;}
    if(family==UINT32_MAX) return 32;
    log_line("graphics queue family=%u flags=0x%x\n",family,qs[family].queueFlags);
    VkFormatProperties fp{}; vkGetPhysicalDeviceFormatProperties(gpu,VK_FORMAT_R8G8B8A8_UNORM,&fp);
    auto need=VK_FORMAT_FEATURE_TRANSFER_SRC_BIT|VK_FORMAT_FEATURE_TRANSFER_DST_BIT;
    if((fp.optimalTilingFeatures&need)!=need) return 33;
    VkPhysicalDeviceMemoryProperties mp{}; vkGetPhysicalDeviceMemoryProperties(gpu,&mp);
    float priority=1; VkDeviceQueueCreateInfo qi{}; qi.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO; qi.queueFamilyIndex=family; qi.queueCount=1; qi.pQueuePriorities=&priority;
    VkDeviceCreateInfo di{}; di.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO; di.queueCreateInfoCount=1; di.pQueueCreateInfos=&qi;
    VkDevice dev{}; VkResult r=vkCreateDevice(gpu,&di,nullptr,&dev); log_line("vkCreateDevice=%d\n",int(r)); if(r!=VK_SUCCESS)return 34;
    auto destroy=reinterpret_cast<PFN_vkDestroyDevice>(vkGetDeviceProcAddr(dev,"vkDestroyDevice")); if(!destroy)return 38;
#define D(f) auto f=reinterpret_cast<PFN_##f>(vkGetDeviceProcAddr(dev,#f)); if(!f){log_line("FAIL missing %s\n",#f);destroy(dev,nullptr);return 35;}
    D(vkGetDeviceQueue) D(vkCreateImage) D(vkDestroyImage) D(vkGetImageMemoryRequirements) D(vkAllocateMemory) D(vkFreeMemory) D(vkBindImageMemory) D(vkCreateBuffer) D(vkDestroyBuffer) D(vkGetBufferMemoryRequirements) D(vkBindBufferMemory) D(vkCreateCommandPool) D(vkDestroyCommandPool) D(vkAllocateCommandBuffers) D(vkBeginCommandBuffer) D(vkEndCommandBuffer) D(vkCmdPipelineBarrier) D(vkCmdClearColorImage) D(vkCmdCopyImageToBuffer) D(vkCreateFence) D(vkDestroyFence) D(vkQueueSubmit) D(vkWaitForFences) D(vkMapMemory) D(vkUnmapMemory) D(vkInvalidateMappedMemoryRanges)
#undef D
    VkQueue queue{}; vkGetDeviceQueue(dev,family,0,&queue);
    VkImage image{}; VkBuffer buf{}; VkDeviceMemory im{},bm{}; VkCommandPool pool{}; VkCommandBuffer cmd{}; VkFence fence{}; void* mapped=nullptr; bool busy=false; int rc=36;
    auto type=[&](uint32_t bits,VkMemoryPropertyFlags required,VkMemoryPropertyFlags preferred){for(int pass=0;pass<2;++pass)for(uint32_t i=0;i<mp.memoryTypeCount;++i){auto want=required|(pass?0:preferred);if((bits&(1u<<i))&&(mp.memoryTypes[i].propertyFlags&want)==want)return i;}return UINT32_MAX;};
#define S(call) r=(call); log_line("%s=%d\n",#call,int(r)); if(r!=VK_SUCCESS)break
    constexpr uint32_t W=64,H=64;
    do {
        if(!queue)break;
        VkImageCreateInfo ic{}; ic.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO; ic.imageType=VK_IMAGE_TYPE_2D; ic.format=VK_FORMAT_R8G8B8A8_UNORM; ic.extent={W,H,1}; ic.mipLevels=1; ic.arrayLayers=1; ic.samples=VK_SAMPLE_COUNT_1_BIT; ic.tiling=VK_IMAGE_TILING_OPTIMAL; ic.usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT; ic.sharingMode=VK_SHARING_MODE_EXCLUSIVE;
        S(vkCreateImage(dev,&ic,nullptr,&image));
        VkMemoryRequirements mr{}; vkGetImageMemoryRequirements(dev,image,&mr); uint32_t it=type(mr.memoryTypeBits,0,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT); if(it==UINT32_MAX)break;
        VkMemoryAllocateInfo ai{}; ai.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO; ai.allocationSize=mr.size; ai.memoryTypeIndex=it;
        S(vkAllocateMemory(dev,&ai,nullptr,&im)); S(vkBindImageMemory(dev,image,im,0));
        VkBufferCreateInfo bc{}; bc.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO; bc.size=W*H*4; bc.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT; bc.sharingMode=VK_SHARING_MODE_EXCLUSIVE; S(vkCreateBuffer(dev,&bc,nullptr,&buf));
        vkGetBufferMemoryRequirements(dev,buf,&mr); uint32_t bt=type(mr.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT,VK_MEMORY_PROPERTY_HOST_COHERENT_BIT); if(bt==UINT32_MAX)break;
        log_line("memory image=%u staging=%u flags=0x%x\n",it,bt,mp.memoryTypes[bt].propertyFlags);
        ai.allocationSize=mr.size; ai.memoryTypeIndex=bt; S(vkAllocateMemory(dev,&ai,nullptr,&bm)); S(vkBindBufferMemory(dev,buf,bm,0));
        VkCommandPoolCreateInfo pc{}; pc.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO; pc.queueFamilyIndex=family; S(vkCreateCommandPool(dev,&pc,nullptr,&pool));
        VkCommandBufferAllocateInfo ca{}; ca.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO; ca.commandPool=pool; ca.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY; ca.commandBufferCount=1; S(vkAllocateCommandBuffers(dev,&ca,&cmd));
        VkCommandBufferBeginInfo bi{}; bi.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO; bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT; S(vkBeginCommandBuffer(cmd,&bi));
        VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}; VkImageMemoryBarrier ib{}; ib.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER; ib.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED; ib.newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL; ib.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT; ib.srcQueueFamilyIndex=ib.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED; ib.image=image; ib.subresourceRange=range;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&ib);
        VkClearColorValue c{}; c.float32[0]=1;c.float32[2]=1;c.float32[3]=1; vkCmdClearColorImage(cmd,image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,&c,1,&range);
        ib.oldLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;ib.newLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;ib.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;ib.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&ib);
        VkBufferImageCopy copy{};copy.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};copy.imageExtent={W,H,1};vkCmdCopyImageToBuffer(cmd,image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,buf,1,&copy);
        VkBufferMemoryBarrier bb{};bb.sType=VK_STRUCTURE_TYPE_BUFFER_MEMORY_BARRIER;bb.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;bb.dstAccessMask=VK_ACCESS_HOST_READ_BIT;bb.srcQueueFamilyIndex=bb.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;bb.buffer=buf;bb.size=VK_WHOLE_SIZE;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,0,nullptr,1,&bb,0,nullptr);
        S(vkEndCommandBuffer(cmd)); VkFenceCreateInfo fi{};fi.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;S(vkCreateFence(dev,&fi,nullptr,&fence));
        VkSubmitInfo si{};si.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO;si.commandBufferCount=1;si.pCommandBuffers=&cmd;log_line("BEGIN queue submit\n");S(vkQueueSubmit(queue,1,&si,fence));busy=true;
        log_line("BEGIN fence wait (10 seconds)\n");S(vkWaitForFences(dev,1,&fence,VK_TRUE,10000000000ull));busy=false;S(vkMapMemory(dev,bm,0,VK_WHOLE_SIZE,0,&mapped));
        if(!(mp.memoryTypes[bt].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)){VkMappedMemoryRange m{};m.sType=VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE;m.memory=bm;m.size=VK_WHOLE_SIZE;S(vkInvalidateMappedMemoryRanges(dev,1,&m));}
        auto p=static_cast<const uint8_t*>(mapped);uint32_t bad=0;for(uint32_t i=0;i<W*H;++i)if(p[i*4]!=255||p[i*4+1]!=0||p[i*4+2]!=255||p[i*4+3]!=255)++bad;
        log_line("GPU pixel[0]=%u,%u,%u,%u; mismatches=%u/%u\n",p[0],p[1],p[2],p[3],bad,W*H);rc=bad?37:0;log_line("%s: GPU offscreen clear/readback\n",rc?"FAIL":"PASS");
    }while(false);
#undef S
    if(busy){log_line("FAIL GPU wait; skip busy resource cleanup\n");return 38;}
    if(mapped)vkUnmapMemory(dev,bm);if(fence)vkDestroyFence(dev,fence,nullptr);if(pool)vkDestroyCommandPool(dev,pool,nullptr);if(buf)vkDestroyBuffer(dev,buf,nullptr);if(image)vkDestroyImage(dev,image,nullptr);if(bm)vkFreeMemory(dev,bm,nullptr);if(im)vkFreeMemory(dev,im,nullptr);destroy(dev,nullptr);return rc;
}

static int gpu_probe() {
    log_line("BEGIN RADV instance (no surface, no rendering)\n");
    auto create = reinterpret_cast<PFN_vkCreateInstance>(vk_icdGetInstanceProcAddr(VK_NULL_HANDLE,"vkCreateInstance"));
    if(!create) { log_line("FAIL: vkCreateInstance missing\n"); return 20; }
    VkApplicationInfo app{}; app.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO;
    app.pApplicationName="StarFox PS5 Recomp Diagnostic"; app.apiVersion=VK_API_VERSION_1_1;
    VkInstanceCreateInfo ci{}; ci.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO; ci.pApplicationInfo=&app;
    VkInstance instance=VK_NULL_HANDLE; VkResult r=create(&ci,nullptr,&instance);
    log_line("vkCreateInstance=%d\n",int(r)); if(r!=VK_SUCCESS) return 21;
    auto destroy = reinterpret_cast<PFN_vkDestroyInstance>(vk_icdGetInstanceProcAddr(instance,"vkDestroyInstance"));
    auto enumerate = reinterpret_cast<PFN_vkEnumeratePhysicalDevices>(vk_icdGetInstanceProcAddr(instance,"vkEnumeratePhysicalDevices"));
    auto properties = reinterpret_cast<PFN_vkGetPhysicalDeviceProperties>(vk_icdGetInstanceProcAddr(instance,"vkGetPhysicalDeviceProperties"));
    int rc=22;
    if(enumerate && properties) {
        uint32_t n=0; r=enumerate(instance,&n,nullptr); log_line("vkEnumeratePhysicalDevices=%d count=%u\n",int(r),n);
        if(r==VK_SUCCESS && n) { VkPhysicalDevice gpu=VK_NULL_HANDLE; n=1; r=enumerate(instance,&n,&gpu);
            if((r==VK_SUCCESS || r==VK_INCOMPLETE) && n && gpu) { VkPhysicalDeviceProperties p{}; properties(gpu,&p);
                log_line("GPU: %s vendor=0x%x device=0x%x API=%u.%u.%u\n",p.deviceName,p.vendorID,p.deviceID,VK_VERSION_MAJOR(p.apiVersion),VK_VERSION_MINOR(p.apiVersion),VK_VERSION_PATCH(p.apiVersion)); rc=gpu_image_test(instance,gpu); }
        }
    }
    if(destroy && rc!=38) destroy(instance,nullptr);
    log_line("RADV GPU test result=%d\n",rc); return rc;
}
#include "ps5_display.inc"
int main() {
    mkdir("/data/starfox-ps5",0777);
    log_file=fopen("/data/starfox-ps5/display_diagnostic_v004.log","w");
    log_line("STARFOX PS5 RECOMP - ANGELSBR V0.0.4 DISPLAY DIAGNOSTIC\n");
    log_line("Log file: %s\n",log_file?"OPEN":"FAILED");
    log_line("BEGIN CPU / translated synthetic program / threads\n");
    int cpu=sf_cpu_tests(); log_line("CPU result=%d\n",cpu);
    int gpu=-1; if(!cpu) gpu=gpu_probe();
    int display=-1; if(!cpu && !gpu) display=display_test();
    log_line("FINAL CPU=%d RADV=%d DISPLAY=%d\n",cpu,gpu,display);
    log_line("END DIAGNOSTIC (no game loaded).\n");
    // The previous version reached END DIAGNOSTIC before SIGSYS. Isolate
    // post-test actions: no POSIX sleep or CRT exit. Splash is tested in display_test only.
    // Keep the process idle and the log flushed; close from the PS5 menu.
    log_line("BEGIN HOLD: no automatic exit; close manually from PS5 menu.\n");
    int32_t wait_rc=sceKernelUsleep(1000000);
    log_line("NATIVE WAIT returned=%d\n",int(wait_rc));
    log_line("BEGIN LOG CLOSE\n");
    if(log_file) { fclose(log_file); log_file=nullptr; }
    // Reopen in append mode to persist evidence that fclose completed.
    log_file=fopen("/data/starfox-ps5/display_diagnostic_v004.log","a");
    log_line("LOG CLOSE returned; append=%s\n",log_file?"OPEN":"FAILED");
    log_line("HOLD READY: close application manually.\n");
    // Leave the append stream open and flushed, avoiding CRT teardown.
    for(;;) {
        sceKernelUsleep(1000000);
    }
}
