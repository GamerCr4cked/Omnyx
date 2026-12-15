shader_type canvas_item;

// A cold, violet lift for dream maps. Exile's real interiors are warm; the
// remembered version should read as a different place, not a tinted screenshot.
uniform float intensity : hint_range(0.0, 1.0) = 0.0;
uniform vec4 dream_tint : source_color = vec4(0.34, 0.42, 0.78, 1.0);

void fragment() {
	// COLOR carries the vertex/draw colour. Multiplying keeps untextured
	// primitives (sign markers, anchor rings) from turning white.
	vec4 src = texture(TEXTURE, UV) * COLOR;
	float luma = dot(src.rgb, vec3(0.299, 0.587, 0.114));
	vec3 lifted = mix(src.rgb, dream_tint.rgb * (0.30 + luma * 1.10), 0.58);
	float pulse = 0.5 + 0.5 * sin(TIME * 1.6);
	float shimmer = 1.0 + 0.035 * intensity * pulse;
	vec3 out_rgb = mix(src.rgb, lifted, intensity) * shimmer;
	COLOR = vec4(out_rgb, src.a);
}
