shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// Instanced grass (MultiMesh blades, sources prop_grass_clump / prop_grass_tall).
// Mesh vertex colour (COLOR_0 of the GLB): R = sway weight (0 root .. 1 tip).
// MultiMesh: use_colors off, use_custom_data ON. INSTANCE_CUSTOM:
//   r = colour variation 0..1, g = height scale (1 = authored), b = phase 0..1, a = unused.
// Global uniforms (project.godot [shader_globals]; set via RenderingServer.global_shader_parameter_set):
//   wind_dir (vec2, world xz direction), wind_strength (float 0..1+), fx_quality (int 0 low, 1 med, 2 high).
// Trample: interactors[i] = (world x, world y, world z, radius); radius 0 = unused. Updated by GrassInteractors helper.

global uniform vec2 wind_dir;
global uniform float wind_strength;
global uniform int fx_quality;

const int MAX_INTERACTORS = 8;

group_uniforms colour;
uniform vec3 base_a : source_color = vec3(0.20, 0.34, 0.09);
uniform vec3 base_b : source_color = vec3(0.34, 0.45, 0.13);
uniform vec3 tip_tint : source_color = vec3(0.62, 0.66, 0.28);
uniform vec3 dry_color : source_color = vec3(0.50, 0.45, 0.20);
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform float albedo_tex_mix : hint_range(0.0, 1.0) = 0.0;
uniform float roughness : hint_range(0.0, 1.0) = 0.7;
uniform float translucency : hint_range(0.0, 1.0) = 0.45;
uniform float normal_up : hint_range(0.0, 1.0) = 0.5;
group_uniforms wind;
uniform float sway_amount = 0.35;
uniform float sway_speed = 1.6;
uniform float gust_scale = 0.08;
group_uniforms interaction;
uniform vec4 interactors[MAX_INTERACTORS];
uniform float trample_bend = 1.1;
uniform float trample_flatten = 0.6;
group_uniforms distance;
uniform float fade_start = 40.0;
uniform float fade_end = 56.0;

varying float v_tip;
varying float v_vary;
varying float v_dry;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	float w = COLOR.r;
	v_tip = w;
	v_vary = clamp(INSTANCE_CUSTOM.r * 0.55 + COLOR.g * 0.6, 0.0, 1.0);
	v_dry = INSTANCE_CUSTOM.a;
	float hscale = max(INSTANCE_CUSTOM.g, 0.0);
	if (INSTANCE_CUSTOM.g == 0.0) {
		hscale = 1.0;
	}
	float dist = distance(origin, CAMERA_POSITION_WORLD);
	float fade = 1.0 - smoothstep(fade_start, fade_end, dist);
	VERTEX.y *= hscale * fade;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;

	vec2 wd = normalize(wind_dir + vec2(0.0001));
	float ph = INSTANCE_CUSTOM.b * 6.2831 + dot(origin.xz, vec2(0.7, 0.4));
	float gust = sin(dot(origin.xz, wd) * gust_scale * 6.2831 - TIME * sway_speed * 0.6) * 0.5 + 0.5;
	float s = sin(TIME * sway_speed + ph) * 0.5 + 0.5;
	float amp = sway_amount * (0.35 + wind_strength) * (0.5 + gust) * w * w;
	vec3 off = vec3(wd.x, 0.0, wd.y) * (s * amp + gust * wind_strength * 0.25 * w * w);
	off.y -= (s * amp) * 0.3;

	int n = fx_quality > 0 ? MAX_INTERACTORS : 2;
	for (int i = 0; i < n; i++) {
		vec4 it = interactors[i];
		if (it.w > 0.0) {
			vec3 d = vec3(wp.x - it.x, 0.0, wp.z - it.z);
			float l = length(d);
			float k = 1.0 - smoothstep(0.0, it.w, l);
			vec3 dir = d / max(l, 0.001);
			off += dir * k * trample_bend * w * w;
			off.y -= k * trample_flatten * w * VERTEX.y;
		}
	}
	vec3 loc = inverse(mat3(MODEL_MATRIX)) * off;
	VERTEX += loc;
}

void fragment() {
	vec3 col = mix(base_a, base_b, v_vary);
	col = mix(col, dry_color * (0.8 + 0.4 * v_vary), v_dry * 0.75);
	col = mix(col * 0.55, col, smoothstep(0.0, 0.6, v_tip));
	col = mix(col, tip_tint, smoothstep(0.65, 1.0, v_tip) * 0.35);
	if (albedo_tex_mix > 0.0) {
		col = mix(col, texture(albedo_tex, UV).rgb * col * 2.0, albedo_tex_mix);
	}
	ALBEDO = col;
	ROUGHNESS = roughness;
	SPECULAR = 0.3;
	vec3 up_view = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	NORMAL = normalize(mix(NORMAL, up_view, normal_up));
	BACKLIGHT = col * translucency;
	AO = mix(0.55, 1.0, v_tip);
	AO_LIGHT_AFFECT = 0.5;
}
