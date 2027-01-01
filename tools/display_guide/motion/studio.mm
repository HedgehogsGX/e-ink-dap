// Off-screen renderer. No window, screen capture, audio device or network.
#import <Metal/Metal.h>
#import <Foundation/Foundation.h>
#include <cstdio>
#include <cstring>
#include <vector>
#include <cstdint>

struct Mesh { uint32_t start, count; };
static std::vector<Mesh> meshes;
static id<MTLDevice> device;
static id<MTLCommandQueue> queue;
static id<MTLRenderPipelineState> shadowPS,scenePS;
static id<MTLComputePipelineState> composePS;
static id<MTLDepthStencilState> ztest;
static id<MTLBuffer> geometry, flexible, finalPixels;
static id<MTLTexture> shadowMap,depth,color,overlay;
static uint32_t opts[4];
constexpr int SHADOW_SIZE=2048, FLEX_MAX=300000;
static id<MTLTexture> surface(MTLPixelFormat f,int w,int h,bool cpu=false) {
    MTLTextureDescriptor *desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:f width:w height:h mipmapped:NO];
    desc.usage=cpu?MTLTextureUsageShaderRead:(MTLTextureUsageShaderRead|MTLTextureUsageRenderTarget);
    desc.storageMode=cpu?MTLStorageModeShared:MTLStorageModePrivate;
    return [device newTextureWithDescriptor:desc];
}

extern "C" int initialize(const char *shaderFile, const char *meshFile,int width,int height,int ss) {
    @autoreleasepool {
        device=MTLCreateSystemDefaultDevice();
        if (!device) {fprintf(stderr,"No Metal device\n");return 1;}
        queue=[device newCommandQueue];
        NSError *err=nil;
        NSString *src=[NSString stringWithContentsOfFile:[NSString stringWithUTF8String:shaderFile]
            encoding:NSUTF8StringEncoding error:&err];
        id<MTLLibrary> lib=[device newLibraryWithSource:src options:nil error:&err];
        if (!lib) {NSLog(@"Shader error: %@",err);return 2;}
        MTLRenderPipelineDescriptor *desc=[MTLRenderPipelineDescriptor new];
        desc.vertexFunction=[lib newFunctionWithName:@"shadowVS"];
        desc.depthAttachmentPixelFormat=MTLPixelFormatDepth32Float;
        shadowPS=[device newRenderPipelineStateWithDescriptor:desc error:&err];
        desc.vertexFunction=[lib newFunctionWithName:@"mainVS"];
        desc.fragmentFunction=[lib newFunctionWithName:@"lit"];
        desc.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Unorm;
        desc.colorAttachments[0].blendingEnabled=YES;
        desc.colorAttachments[0].sourceRGBBlendFactor=MTLBlendFactorSourceAlpha;
        desc.colorAttachments[0].destinationRGBBlendFactor=MTLBlendFactorOneMinusSourceAlpha;
        scenePS=[device newRenderPipelineStateWithDescriptor:desc error:&err];
        composePS=[device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"compose"] error:&err];
        if(!shadowPS || !scenePS || !composePS){NSLog(@"Pipeline error: %@",err);return 3;}
        MTLDepthStencilDescriptor *d=[MTLDepthStencilDescriptor new];
        d.depthCompareFunction=MTLCompareFunctionLessEqual;
        d.depthWriteEnabled=YES;
        ztest=[device newDepthStencilStateWithDescriptor:d];
        FILE *f=fopen(meshFile,"rb");
        if (!f) return 4;
        char name[32]; uint32_t count;
        std::vector<uint8_t> buf;
        while(fread(name,32,1,f)==1 && fread(&count,4,1,f)==1){
            size_t n=buf.size();
            meshes.push_back({uint32_t(n/32),count});
            buf.resize(n+count*32);
            if(fread(buf.data()+n,32,count,f)!=count)return 5;
        }
        fclose(f);
        geometry=[device newBufferWithBytes:buf.data() length:buf.size() options:MTLResourceStorageModeShared];
        flexible=[device newBufferWithLength:FLEX_MAX*32 options:MTLResourceStorageModeShared];
        opts[0]=width;opts[1]=height;opts[2]=ss;
        color=surface(MTLPixelFormatRGBA8Unorm,width*ss,height*ss);
        depth=surface(MTLPixelFormatDepth32Float,width*ss,height*ss);
        shadowMap=surface(MTLPixelFormatDepth32Float,SHADOW_SIZE,SHADOW_SIZE);
        overlay=surface(MTLPixelFormatRGBA8Unorm,width,height,true);
        finalPixels=[device newBufferWithLength:width*height*4 options:MTLResourceStorageModeShared];
        return 0;
    }
}

// Each draw record is a column-major transform, colour override, mesh ID
// and view mask. Camera records also contain their output viewport.
extern "C" void *renderFrame(const float *views,int passes,const float *models,
                  int draws,const void *leads,int vertices,int active,const void *labels) {
    @autoreleasepool {
        if(vertices>FLEX_MAX) return nullptr;
        if(vertices)memcpy(flexible.contents,leads,vertices*32);
        int w=opts[0],h=opts[1],ss=opts[2];
        if(labels)[overlay replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0 withBytes:labels bytesPerRow:w*4];
        id<MTLCommandBuffer> cmd=[queue commandBuffer];
        for(int p=0;p<passes;++p){
            const float *c=views+p*52;
            for(int stage=0;stage<2;++stage){
                MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
                pass.depthAttachment.texture=stage?depth:shadowMap;
                // Close-ups and inset occupy independent depth spaces.
                pass.depthAttachment.loadAction=(stage && p)?MTLLoadActionLoad:MTLLoadActionClear;
                pass.depthAttachment.storeAction=MTLStoreActionStore;
                pass.depthAttachment.clearDepth=1;
                if(stage){
                    pass.colorAttachments[0].texture=color;
                    pass.colorAttachments[0].loadAction=p?MTLLoadActionLoad:MTLLoadActionClear;
                    pass.colorAttachments[0].storeAction=MTLStoreActionStore;
                    pass.colorAttachments[0].clearColor=MTLClearColorMake(.82,.88,.89,1);
                }
                id<MTLRenderCommandEncoder> e=[cmd renderCommandEncoderWithDescriptor:pass];
                if(stage){
                    MTLViewport viewport={c[48]*ss,c[49]*ss,c[50]*ss,c[51]*ss,0,p==2?.15:1.};
                    [e setViewport:viewport];
                    [e setScissorRect:MTLScissorRect{NSUInteger(viewport.originX),NSUInteger(viewport.originY),
                      NSUInteger(viewport.width),NSUInteger(viewport.height)}];
                    [e setFragmentTexture:shadowMap atIndex:0];
                    [e setFragmentBytes:c length:192 atIndex:2];
                }else [e setDepthBias:0 slopeScale:1.15 clamp:0.0005];
                [e setVertexBytes:c length:192 atIndex:2];
                [e setRenderPipelineState:stage?scenePS:shadowPS];
                [e setDepthStencilState:ztest];
                [e setCullMode:MTLCullModeNone];
                // A separate pass makes earlier leads see-through where
                // they would otherwise mask the current insertion.
                for(int old=0;old<=1;++old){
                    if(old && !stage && passes==3 && p!=2)continue;
                    [e setVertexBuffer:geometry offset:0 atIndex:0];
                    for(int i=0;i<draws;++i){
                        const float *m=models+22*i;
                        if(!(int(m[21])&(1<<p)) || (m[19]<0)!=old)continue;
                        Mesh b=meshes[int(m[20])];
                        float tr[20]; memcpy(tr,m,80);
                        if(old && p==2)tr[19]=-tr[19]-1;
                        [e setVertexBytes:tr length:80 atIndex:1];
                        [e drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:b.start vertexCount:b.count];
                    }
                    int start=old?active:0, count=old?vertices-active:active;
                    if(count){
                        float unit[]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1,0,0,0,0};
                        if(old) {
                            if(p==2){unit[16]=.51;unit[17]=.57;unit[18]=.62;unit[19]=.65;}
                            else unit[19]=-1;
                        }
                        [e setVertexBuffer:flexible offset:0 atIndex:0];
                        [e setVertexBytes:unit length:80 atIndex:1];
                        [e drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:start vertexCount:count];
                    }
                }
                [e endEncoding];
            }
        }
        id<MTLComputeCommandEncoder> ce=[cmd computeCommandEncoder];
        [ce setComputePipelineState:composePS];[ce setTexture:color atIndex:0];
        [ce setTexture:depth atIndex:1];[ce setTexture:overlay atIndex:2];
        [ce setBuffer:finalPixels offset:0 atIndex:0];[ce setBytes:opts length:16 atIndex:1];
        [ce dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(16,16,1)];
        [ce endEncoding];[cmd commit];[cmd waitUntilCompleted];
        if(cmd.status==MTLCommandBufferStatusError){NSLog(@"%@",cmd.error);return nullptr;}
        return finalPixels.contents;
    }
}
