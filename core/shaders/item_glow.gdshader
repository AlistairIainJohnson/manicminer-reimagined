shader_type canvas_item;

uniform float speed : hint_range(0.5, 8.0) = 3.0;

void fragment() {
	vec4 tex = texture(TEXTURE, UV);
	float phase = mod(TIME * speed, 4.0);
	vec3 c0 = vec3(1.0, 0.2, 0.9); // Magenta
	vec3 c1 = vec3(1.0, 0.9, 0.2); // Yellow
	vec3 c2 = vec3(0.2, 0.95, 1.0); // Cyan
	vec3 c3 = vec3(0.2, 1.0, 0.4); // Green
	vec3 tint = mix(c0, c1, clamp(phase, 0.0, 1.0));
	tint = mix(tint, c2, clamp(phase - 1.0, 0.0, 1.0));
	tint = mix(tint, c3, clamp(phase - 2.0, 0.0, 1.0));
	tint = mix(tint, c0, clamp(phase - 3.0, 0.0, 1.0));
	COLOR = vec4(mix(tex.rgb, tex.rgb * tint * 1.25, 0.55), tex.a);
}
