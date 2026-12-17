precision highp float;
varying vec2 uv0;
uniform sampler2D inputImageTexture;
uniform float scale;
uniform float offsetX;
uniform float offsetY;
uniform float ratio;
uniform int imageWidth;
uniform int imageHeight;

uniform float border;
uniform vec4 borderColor;
uniform float radius;

const int T_INNER = 0;
const int T_INNER_BORD = 1;
const int T_BORD = 2;
const int T_BORD_OUT = 3;
const int T_OUT = 4;
const int T_INNER_OUT = 5;

int checkDisType(float coord, float dis, out float alpha)
{
    float innerLine = dis - border - 1.0;
    float innerLine_1 = innerLine + 1.0;
    float dis_1 = dis - 1.0;
    if(border < 0.5)
    {
        if(coord < innerLine)
        {
            return T_INNER;
        }else if(coord < innerLine_1)
        {
            alpha = smoothstep(innerLine, innerLine_1, coord);
            return T_INNER_OUT;
        }else{
            return T_OUT;
        }
    }else{
        if(coord < innerLine)
        {
            return T_INNER;
        }else if(coord < innerLine_1)
        {
            alpha = smoothstep(innerLine, innerLine_1, coord);
            return T_INNER_BORD;
        }else if(coord < dis_1)
        {
            return T_BORD;
        }else if(coord < dis)
        {
            alpha = smoothstep(dis_1, dis, coord);
            return T_BORD_OUT;
        }else{
            return T_OUT;
        }
    }
}

int checkFragType(vec2 coord, float halfW, float halfH, out float alpha)
{
    float xcorner = halfW - radius;
    float ycorner = halfH - radius;
    if(coord.x < xcorner)
    {
        return checkDisType(coord.y, halfH, alpha);
    }else if(coord.y < ycorner)
    {
        return checkDisType(coord.x, halfW, alpha);
    }else{
        float dis = distance(coord, vec2(xcorner, ycorner));
        return checkDisType(dis, radius, alpha);
    }
}

void main()
{
    vec2 WH = vec2(float(imageWidth), float(imageHeight));
    vec2 halfWH = WH * 0.5;
    vec2 coord = gl_FragCoord.xy - halfWH;
    coord = abs(coord);
    float alpha = 0.0;
    int fragType = checkFragType(coord, halfWH.x - 1.0, halfWH.y - 1.0, alpha);
    vec4 curColor = texture2D(inputImageTexture, uv0);
    if(fragType == T_INNER)
    {
        gl_FragColor = curColor;
    }else if(fragType == T_INNER_BORD)
    {
        gl_FragColor = mix(curColor, borderColor, alpha);
    }else if(fragType == T_BORD)
    {
        gl_FragColor = borderColor;
    }else if(fragType == T_BORD_OUT)
    {
        gl_FragColor = vec4(borderColor.rgb, borderColor.a * (1.0 - alpha));
    }else if(fragType == T_INNER_OUT)
    {
        gl_FragColor =  vec4(curColor.rgb, curColor.a * (1.0 - alpha));
    }else{
        discard;
    }
}