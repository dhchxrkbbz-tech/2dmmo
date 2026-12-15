shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// River / lake / sea surface. Flat or gently sloped mesh; the sea material adds a Gerstner-style vertex swell (swell_amp).
// Transparent pass: refracts the screen, depth-tints, shore foam from scene depth. Note: Godot's SSR only reflects onto
// opaque surfaces, so water reflections come from sky/reflection probes/SDFGI specular (low roughness, high specular here).
// Flow: flow_dir (world xz, metres/second direction) or, with use_flow_map, flow_map (RG = direction 0.5-centred) over
// flow_origin/flow_size (world xz rect). Normals scroll in two opposite-phase layers (flow-map blend, no pop).
// Textures: normal_a / normal_b tileable normal maps (WaterMaterial.make() builds noise ones), foam_tex tileable greyscale noise.
// fx_quality global (0/1/2): 0 = no refraction/depth read (cheap flat tint), 1 = refraction, 2 = + second normal layer.

global uniform int fx_quality;
global uniform vec2 wind_dir;
global uniform float wind_strength;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;

group_uniforms colour;
uniform vec3 shallow_color : source_color = vec3(0.12, 0.38, 0.40);
uniform vec3 deep_color : source_color = vec3(0.02, 0.10, 0.17);
uniform float depth_scale = 1.6;
uniform float clarity : hint_range(0.0, 1.0) = 0.65;
uniform vec3 absorb = vec3(0.42, 0.10, 0.06);  // Beer-Lambert absorption per metre (red goes first)
uniform float roughness : hint_range(0.0, 1.0) = 0.06;
uniform float specular : hint_range(0.0, 1.0) = 0.9;
uniform float fresnel_max : hint_range(0.0, 1.0) = 1.0;  // grazing specular cap (low under a canopy: the sky is hidden)
group_uniforms flow;
uniform vec2 flow_dir = vec2(1.0, 0.0);
uniform float flow_speed = 0.12;
uniform float swell_amp = 0.0;  // metres; > 0 on big open water
uniform float swell_len = 16.0;
uniform float foam_crest = 0.0;
uniform bool use_flow_map = false;
uniform sampler2D flow_map : hint_default_black, filter_linear, repeat_disable;
uniform vec2 flow_origin = vec2(-100.0, -100.0);
uniform vec2 flow_size = vec2(200.0, 200.0);
uniform sampler2D normal_a : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_b : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float normal_scale = 0.25;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.8;
group_uniforms refraction_foam;
uniform float refraction_strength = 0.05;
uniform sampler2D foam_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 foam_color : source_color = vec3(0.78, 0.86, 0.88);
uniform float foam_depth = 0.16;
uniform float foam_scale = 0.35;
uniform float foam_speed = 0.05;

varying vec3 w_pos;
varying float v_crest;

// Three Gerstner-ish swell trains; returns the height and writes the analytic normal.
float swell(vec2 p, float t, out vec3 n) {
	const vec2 D0 = vec2(0.8, 0.6);
	const vec2 D1 = vec2(-0.5, 0.86);
	const vec2 D2 = vec2(0.96, -0.28);
	float k0 = 6.2832 / swell_len;
	float k1 = 6.2832 / (swell_len * 0.55);
	float k2 = 6.2832 / (swell_len * 0.31);
	float a0 = swell_amp;
	float a1 = swell_amp * 0.5;
	float a2 = swell_amp * 0.22;
	float ph0 = dot(D0, p) * k0 - t * sqrt(9.81 * k0) * 0.7;
	float ph1 = dot(D1, p) * k1 - t * sqrt(9.81 * k1) * 0.7;
	float ph2 = dot(D2, p) * k2 - t * sqrt(9.81 * k2) * 0.7;
	float h = a0 * sin(ph0) + a1 * sin(ph1) + a2 * sin(ph2);
	vec2 g = D0 * a0 * k0 * cos(ph0) + D1 * a1 * k1 * cos(ph1) + D2 * a2 * k2 * cos(ph2);
	n = normalize(vec3(-g.x, 1.0, -g.y));
	return h;
}

void vertex() {
	w_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_crest = 0.0;
	if (swell_amp > 0.0) {
		vec3 n;
		float h = swell(w_pos.xz, TIME, n);
		VERTEX.y += h;
		NORMAL = n;
		v_crest = clamp(h / (swell_amp * 1.4) * 0.5 + 0.5, 0.0, 1.0);
	}
}

float scene_view_depth(vec2 uv, mat4 inv_proj) {
	float d = textureLod(depth_tex, uv, 0.0).r;
	vec4 v = inv_proj * vec4(uv * 2.0 - 1.0, d, 1.0);
	v.xyz /= v.w;
	return -v.z;
}

void fragment() {
	vec2 dir = flow_dir;
	if (length(dir) < 0.0001 && !use_flow_map) {
		dir = wind_dir * (0.25 + wind_strength);
	}
	if (use_flow_map) {
		vec2 fuv = (w_pos.xz - flow_origin) / flow_size;
		vec2 f = texture(flow_map, clamp(fuv, vec2(0.0), vec2(1.0))).rg * 2.0 - 1.0;
		dir = f;
	}
	float speed = length(dir) * flow_speed;
	vec2 d = length(dir) > 0.0001 ? normalize(dir) : vec2(0.0);
	float t0 = fract(TIME * 0.25);
	float t1 = fract(TIME * 0.25 + 0.5);
	float mixw = abs(t0 * 2.0 - 1.0);
	vec2 uv = w_pos.xz * normal_scale;
	vec2 o0 = -d * speed * 4.0 * t0;
	vec2 o1 = -d * speed * 4.0 * t1;
	vec3 na = mix(texture(normal_a, uv + o0).rgb, texture(normal_a, uv + o1 + 0.37).rgb, mixw);
	vec3 nn = na * 2.0 - 1.0;
	if (fx_quality > 1) {
		vec3 nb = texture(normal_b, uv * 1.7 + vec2(-o0.y, o0.x) * 0.6).rgb * 2.0 - 1.0;
		vec3 nc = texture(normal_a, uv * 0.43 + vec2(TIME * 0.011, -TIME * 0.007) + 0.61).rgb * 2.0 - 1.0;
		nn = normalize(nn + nb * 0.7 + nc * 0.55);
	}
	nn.xy *= normal_strength;
	NORMAL_MAP = normalize(nn) * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 1.0;

	ROUGHNESS = roughness;
	SPECULAR = specular;
	METALLIC = 0.0;

	float wd = 1.0;
	float depth_fade = 0.5;
	vec3 under = vec3(0.0);
	float foam = 0.0;
	if (fx_quality > 0) {
		float surf = -VERTEX.z;
		float bed = scene_view_depth(SCREEN_UV, INV_PROJECTION_MATRIX);
		wd = max(bed - surf, 0.0);
		vec2 ruv = SCREEN_UV + nn.xy * refraction_strength * clamp(wd, 0.0, 1.0);
		float rbed = scene_view_depth(ruv, INV_PROJECTION_MATRIX);
		if (rbed < surf) {
			ruv = SCREEN_UV;
			rbed = bed;
		}
		wd = max(rbed - surf, 0.0);
		depth_fade = 1.0 - exp(-wd * depth_scale);
		under = textureLod(screen_tex, ruv, 0.0).rgb;
		vec2 fuv = w_pos.xz * foam_scale + d * TIME * foam_speed;
		float fn = texture(foam_tex, fuv).r;
		float lap = 0.5 + 0.5 * sin(TIME * 1.1 + fn * 6.0);
		float edge = 1.0 - smoothstep(0.0, foam_depth * (0.55 + 0.6 * lap), wd);
		foam = clamp(edge * smoothstep(0.35, 0.8, fn + edge * 0.35), 0.0, 1.0) * 0.8;
		foam = max(foam, smoothstep(0.82, 1.0, v_crest) * foam_crest * smoothstep(0.45, 0.75, fn));
		under *= exp(-absorb * wd * 1.4);
	}
	float fres = pow(1.0 - clamp(dot(normalize(NORMAL + vec3(nn.x, 0.0, nn.y) * 0.25), VIEW), 0.0, 1.0), 4.0);
	vec3 body = mix(shallow_color, deep_color, depth_fade);
	vec3 refracted = mix(body, under * shallow_color * 1.6, clarity * (1.0 - depth_fade));
	ALBEDO = mix(body * 0.35, foam_color, foam);
	EMISSION = refracted * (1.0 - foam) * 0.8 * (1.0 - 0.6 * fres);
	ROUGHNESS = mix(roughness, 0.8, foam);
	SPECULAR = mix(specular, fresnel_max, fres);
	ALPHA = fx_quality > 0 ? smoothstep(0.0, 0.06, wd) : 0.9;
}
