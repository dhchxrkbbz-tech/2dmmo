shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// Trees / bushes / ferns (GLB kit, ART_GUIDE 4e). Vertex colour (COLOR_0): R = sway weight (trunk bend, 0 root .. 1 crown),
// G = flutter phase, B = leaf mask (flutter only where B > 0). Textures: albedo, tangent normal (OpenGL +Y), ORM (R=AO, G=rough, B=metal).
// Global uniforms (project.godot [shader_globals]): wind_dir (vec2), wind_strength (float), fx_quality (int).
// Per-instance: shake (float 0..1) = impulse when a bush is touched/hit; decays to 0 (FoliageMaterial.shake drives it).
// Apply to imported GLBs with FoliageMaterial.apply(node).

global uniform vec2 wind_dir;
global uniform float wind_strength;
global uniform int fx_quality;

instance uniform float shake : hint_range(0.0, 1.0) = 0.0;

group_uniforms textures;
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform bool use_normal_tex = false;
uniform bool use_orm_tex = false;
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;
uniform float roughness_fallback : hint_range(0.0, 1.0) = 0.8;
uniform float alpha_cut : hint_range(0.0, 1.0) = 0.0;
uniform float translucency : hint_range(0.0, 1.0) = 0.25;
group_uniforms wind;
uniform float trunk_sway = 0.06;
uniform float trunk_speed = 0.9;
uniform float flutter_amount = 0.04;
uniform float flutter_speed = 5.0;
uniform float shake_amount = 0.12;
uniform float shake_speed = 28.0;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	vec2 wd = normalize(wind_dir + vec2(0.0001));
	float w = COLOR.r;
	float phase = COLOR.g * 6.2831 + dot(origin.xz, vec2(0.37, 0.53));
	float gust = sin(dot(origin.xz, wd) * 0.12 - TIME * 0.7) * 0.5 + 0.5;
	float bend = w * w * trunk_sway * (0.3 + wind_strength) * (0.6 + gust);
	float slow = sin(TIME * trunk_speed + phase * 0.3) * 0.5 + 0.5;
	vec3 off = vec3(wd.x, 0.0, wd.y) * bend * (0.6 + slow * 0.8);
	if (fx_quality > 0) {
		float f = sin(TIME * flutter_speed + phase) * cos(TIME * flutter_speed * 0.63 + phase * 1.7);
		off += vec3(f, f * 0.6, -f) * flutter_amount * COLOR.b * (0.2 + wind_strength);
	}
	float sk = sin(TIME * shake_speed + phase) * shake * shake_amount * (0.3 + w);
	off += vec3(sk, 0.0, sk * 0.7);
	VERTEX += inverse(mat3(MODEL_MATRIX)) * off;
}

void fragment() {
	vec4 a = texture(albedo_tex, UV) * albedo_color;
	if (alpha_cut > 0.0 && a.a < alpha_cut) {
		discard;
	}
	ALBEDO = a.rgb;
	if (use_orm_tex) {
		vec3 orm = texture(orm_tex, UV).rgb;
		AO = orm.r;
		ROUGHNESS = orm.g;
		METALLIC = orm.b;
	} else {
		ROUGHNESS = roughness_fallback;
	}
	if (use_normal_tex && fx_quality > 0) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
		NORMAL_MAP_DEPTH = normal_strength;
	}
	BACKLIGHT = a.rgb * translucency * COLOR.b;
}
