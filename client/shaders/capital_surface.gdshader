shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Wood, plaster, shingle and iron of the capital (C-071). UVs are world-scale (one tile = 2 m); the tile albedo has a mean
// of ~0.5 and is multiplied by 2 x the vertex colour (the concept tint). ORM: R AO, G roughness, B height.
uniform sampler2D albedo_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float metal : hint_range(0.0, 1.0) = 0.0;
uniform float normal_depth : hint_range(0.0, 2.0) = 1.0;

void fragment() {
	vec3 a = texture(albedo_tex, UV).rgb;
	vec3 orm = texture(orm_tex, UV).rgb;
	ALBEDO = COLOR.rgb * a * 2.0;
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = normal_depth;
	ROUGHNESS = orm.g;
	METALLIC = metal;
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.6;
}
