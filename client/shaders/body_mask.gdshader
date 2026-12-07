shader_type spatial;
// Hero body PBR (albedo/normal/ORM) with per-zone hiding driven by bone weights.
// bone_zone[i] = zone bitmask of skin bind i; hidden_mask = zones covered by equipped armor.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform float normal_scale = 1.0;
uniform float roughness_mult = 1.0;
uniform float metallic_mult = 1.0;
uniform int hidden_mask = 0;
uniform int bone_zone[128];

varying float v_hide;

void vertex() {
	float h = 0.0;
	for (int i = 0; i < 4; i++) {
		int idx = clamp(int(BONE_INDICES[i]), 0, 127);
		if ((bone_zone[idx] & hidden_mask) != 0) {
			h += BONE_WEIGHTS[i];
		}
	}
	v_hide = h;
}

void fragment() {
	if (v_hide > 0.5) {
		discard;
	}
	ALBEDO = (texture(albedo_tex, UV) * albedo_color).rgb;
	vec3 orm = texture(orm_tex, UV).rgb;
	AO = orm.r;
	ROUGHNESS = orm.g * roughness_mult;
	METALLIC = orm.b * metallic_mult;
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = normal_scale;
}
