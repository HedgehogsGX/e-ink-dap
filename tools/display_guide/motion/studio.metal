#include <metal_stdlib>
using namespace metal;

struct Vertex {
    packed_float3 p, n;
    uint rgb;
    float metal;
};
struct Transform { float4x4 model; float4 tint; };
struct Camera {
    float4x4 view, light;
    float4 eye, lamp;
    float4 point, axis;  // Highlight the receiving hole in the plane of the board.
};
struct Vary {
    float4 screen [[position]];
    float3 pos, normal;
    half3 base;
    half metal;
    half previous;
};
vertex float4 shadowVS(const device Vertex *v [[buffer(0)]],constant Transform &tr [[buffer(1)]],
                       constant Camera &c [[buffer(2)]],uint i [[vertex_id]]) {
    return c.light * (tr.model * float4(v[i].p,1));
}
vertex Vary mainVS(const device Vertex *v [[buffer(0)]],constant Transform &tr [[buffer(1)]],
                   constant Camera &c [[buffer(2)]],uint i [[vertex_id]]) {
    Vary o;
    float4 p=tr.model*float4(v[i].p,1);
    o.screen=c.view*p;
    o.pos=p.xyz;
    o.normal=(tr.model*float4(v[i].n,0)).xyz;
    uint rgb=v[i].rgb;
    half3 sc=half3((rgb>>16)&255,(rgb>>8)&255,rgb&255)/255.h;
    o.previous=tr.tint.w<0?1:0;
    o.base=mix(sc,half3(tr.tint.xyz),half(tr.tint.w<0?-1-tr.tint.w:tr.tint.w));
    o.metal=half(v[i].metal);
    return o;
}
fragment half4 lit(Vary in [[stage_in]],constant Camera &c [[buffer(2)]],depth2d<float> sm [[texture(0)]]) {
    float3 N=normalize(in.normal),V=c.eye.xyz,L=c.lamp.xyz;
    if(dot(V,N)<0) N=-N;
    float nv=saturate(dot(V,N)), nl=saturate(dot(N,L));
    float4 lp=c.light*float4(in.pos+N*c.lamp.w,1);
    float2 uv=lp.xy*float2(.5,-.5)+.5;
    constexpr sampler S(filter::linear,address::clamp_to_edge,compare_func::less_equal);
    float d=lp.z-0.000035;
    float2 texel=1.0/sm.get_width();
    float shadow=0;
    if(nl>0 && all(uv>0) && all(uv<1)){
        for(int j=-1;j<=1;j++) for(int k=-1;k<=1;k++)
            shadow+=sm.sample_compare(S,uv+float2(k,j)*texel*1.34,d);
        shadow/=9;
    }
    float3 r=reflect(-V,N);
    float3 base=float3(in.base);
    float m=in.metal;
    float3 hemi=mix(float3(.29,.34,.40),float3(.59,.65,.72),N.z*.5+.5);
    float3 illumination=hemi+.59*nl*shadow*float3(1.03,1.,.94)
                        + .106*saturate(dot(N,normalize(float3(.5,.64,.6))));
    float3 diffuse=base*base*illumination*(1.-m*.18);
    float3 h=normalize(L+V);
    float shine=pow(saturate(dot(N,h)),mix(40.,84.,m))*(.075+.21*m)*shadow;
    float strip=pow(saturate(1.-abs(dot(r,normalize(float3(.65,.1,.75)))-.6)),12.);
    float rim=pow(1.-nv,4.);
    float3 spec=float3(shine+.052*rim+strip*(.024+.13*m));
    float3 col=sqrt(max(diffuse+spec,0.0));
    if(c.point.w>0){
        float3 v=in.pos-c.point.xyz;
        float z=dot(v,c.axis.xyz);
        if(abs(z)<.30){
            float rad=length(v-z*c.axis.xyz);
            float w=c.axis.w;
            float ring=1.-smoothstep(.12,.25,abs(rad-w));
            float blur=1.-smoothstep(w-.15,w+.65,rad);
            col=mix(col,float3(1.,.71,.07),c.point.w*(.90*ring+.32*blur));
        }
    }
    float opacity=1.;
    if(in.previous>0){
        // Measure image-plane distance to the axis of the active plug.
        float3 lateral=normalize(cross(c.eye.xyz,c.axis.xyz));
        float offset=abs(dot(in.pos-c.point.xyz,lateral));
        float across=smoothstep(1.13,1.59,offset);
        float high=smoothstep(22.,32.,in.pos.z);
        opacity=mix(.095,.93,across*(1.-high));
        col=mix(col,float3(.40,.48,.50),.16);
    }
    return half4(half3(col),half(opacity));
}

// Contact shading follows the depth discontinuities in the actual frame.
kernel void compose(texture2d<half,access::read> original [[texture(0)]],
                    depth2d<float,access::read> depth [[texture(1)]],
                    texture2d<half,access::read> type [[texture(2)]],
                    device uchar4 *dst [[buffer(0)]],constant uint4 &opts [[buffer(1)]],
                    uint2 p [[thread_position_in_grid]]) {
    if(p.x>=opts.x || p.y>=opts.y) return;
    uint scale=opts.z;
    uint2 uv=p*scale;
    half3 color=original.read(uv).rgb;
    if(scale==2) color=(color+original.read(uv+uint2(1,0)).rgb+original.read(uv+uint2(0,1)).rgb+
                       original.read(uv+uint2(1,1)).rgb)*.25h;
    float z=depth.read(uv);
    float occ=0.;
    int2 lim=int2(opts.xy*scale)-1;
    constexpr float2 offsets[16]={{2,0},{-2,0},{0,2},{0,-2},{4,4},{4,-4},{-4,-4},{-4,4},
                        {10,1},{-10,-1},{-1,10},{1,-10},{14,14},{-14,14},{-14,-14},{14,-14}};
    for (uint i=0;i<16;i++){
        int2 q=clamp(int2(uv)+int2(offsets[i]*float(scale)),int2(0),lim);
        float dz=(z-depth.read(uint2(q)))*800.;
        occ+=saturate(dz*(i<4?4.f:2.f)-.15f)*saturate(1.f-abs(dz)*.05f);
    }
    color*=half(1.-occ*.028);
    half4 ui=type.read(p);
    color=mix(color,ui.rgb,ui.a);
    dst[p.y*opts.x+p.x]=uchar4(half4(saturate(color),1.h)*255.h+.5h);
}
