precision highp float;
precision highp int;

uniform sampler2D u_mask;
uniform sampler2D u_aCameraRT;
uniform sampler2D u_vertBlurTexture;
uniform float u_intensity;

varying highp vec2 textureCoordinate;

void main() {
    vec4 color = texture2D(u_aCameraRT, textureCoordinate);
    float mask = texture2D(u_mask, vec2(textureCoordinate.s, 1.0 - textureCoordinate.t)).r;
    vec4 blur = texture2D(u_vertBlurTexture, textureCoordinate);
    blur.a = 1.0;
    
    vec4 mixed = mix(blur, color, mask);
    gl_FragColor = mixed;
}
