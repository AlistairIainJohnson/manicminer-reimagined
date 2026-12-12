shader_type canvas_item;

uniform float scanline_strength : hint_range(0.0, 0.5) = 0.16;
uniform float vignette_strength : hint_range(0.0, 0.6) = 0.22;

void fragment() {
	vec2 uv = UV;
	float scan = sin(uv.y * 1080.0 * 3.14159) * 0.5 + 0.5;
	float vig = distance(uv, vec2(0.5)) * 1.414;
	float alpha = scan * scanline_strength + (vig * vig) * vignette_strength;
	COLOR = vec4(0.0, 0.0, 0.0, clamp(alpha, 0.0, 0.55));
}
