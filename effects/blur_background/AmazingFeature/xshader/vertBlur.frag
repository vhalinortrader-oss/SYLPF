precision highp float;
uniform sampler2D u_horzBlurTexture;
uniform highp float texelWidthOffset;
uniform highp float texelHeightOffset;

uniform sampler2D u_mask;

varying vec2 vUV;
varying vec2 vStep;

void main()
{
    //float gc[8] = float[](0.067540, 0.130499, 0.113686, 0.088692, 0.061965, 0.038768, 0.021721, 0.010898);
    //float sf[7] = float[](1.489585, 3.475713, 5.461879, 7.448104, 9.434408, 11.420812, 13.407332);
    float gc[8];
    gc[0] = 0.067540;
    gc[1] = 0.130499;
    gc[2] = 0.113686;
    gc[3] = 0.088692;
    gc[4] = 0.061965;
    gc[5] = 0.038768;
    gc[6] = 0.021721;
    gc[7] = 0.010898;
    float sf[7];
    sf[0] = 1.489585;
    sf[1] = 3.475713;
    sf[2] = 5.461879;
    sf[3] = 7.448104;
    sf[4] = 9.434408;
    sf[5] = 11.420812;
    sf[6] = 13.407332;

    float w = (1.0 - texture2D(u_mask, vec2(vUV.s, 1.0 - vUV.t)).r) * gc[0];
    vec4 color = texture2D(u_horzBlurTexture, vUV) * w;
	for (int i = 1; i < 8; ++i) {
        vec2 uv1 = vUV + vStep * sf[i-1];
        uv1.t = 1.0 - uv1.t;
        vec2 uv2 = vUV - vStep * sf[i-1];
        uv2.t = 1.0 - uv2.t;
        float w1 = (1.0 - texture2D(u_mask, uv1).r) * gc[i];
        float w2 = (1.0 - texture2D(u_mask, uv2).r) * gc[i];
        color = color + texture2D(u_horzBlurTexture, vUV + vStep * sf[i-1]) * w1;
        color = color + texture2D(u_horzBlurTexture, vUV - vStep * sf[i-1]) * w2;
        w = w + w1 + w2;
    }

    gl_FragColor = color / (w + 1e-5);
}
