precision highp float;
varying vec2 uv0;
uniform sampler2D inputImageTexture;
uniform float scale;
uniform float offsetX;
uniform float offsetY;
uniform float ratio;
uniform int imageWidth;
uniform int imageHeight;


#define PI 3.14159265



float circle(float r, vec2 uv){ 
    return smoothstep(r-0.003,r+0.003,length(uv));
}

vec4 CircleMask(vec2 uv, vec2 center, float radius,float ratio){
    float isInCircle = 0.;
    vec2 res = uv;
    res.x -= center.x;
    res.y -= center.y;
    if (imageWidth < imageHeight){
        res.y = res.y/ratio;

    }else{
        res.x = res.x*ratio;
    }
    
    isInCircle = circle(radius,res);
    res.y += center.y;
    vec4 color = vec4(isInCircle,isInCircle,isInCircle,1.0);
    
    return color;
}

void main()
{
    vec2 uv1 = uv0;
    uv1 -= 0.5;
    uv1 /= scale;
    uv1 += 0.5;
    vec4 curColor = texture2D(inputImageTexture,uv1);
    vec4 maskCol = CircleMask(uv0,vec2(offsetX,offsetY), 0.5*scale,ratio);
    vec4 resultColor = curColor *  (1.0-maskCol.r);
    gl_FragColor = resultColor;
}