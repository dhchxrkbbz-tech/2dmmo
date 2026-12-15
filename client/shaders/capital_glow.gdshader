shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Lit windows, lanterns and glow panes of the capital (C-071). Vertex colour rgb = emission (the strength is baked in).
void fragment() {
	ALBEDO = COLOR.rgb * 0.25;
	ROUGHNESS = 0.6;
	EMISSION = COLOR.rgb;
}
