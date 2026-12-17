attribute vec3 attPosition;
attribute vec2 attUV;

uniform float texelWidthOffset;
uniform float texelHeightOffset;

varying vec2 vUV;
varying vec2 vStep;

void main()
{
    vStep = vec2(0.0, texelHeightOffset);
	vUV = attUV;
    gl_Position = vec4(attPosition, 1.);
}
