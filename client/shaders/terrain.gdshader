shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Terrain material for the shared/world data (shared/world/README.md): 6 height-blended layers from two control maps,
// plus triplanar rock on steep slopes. Plain ShaderMaterial for A's heightfield mesh(es) (Terrain3D addon is not in the repo).
// Inputs:
//   control_a = splat.png (RGBA = grass, dirt, rock/cliff, path), control_b = splat2.png (R = sand/bank, G = snow). Linear filter,
//     no mipmaps needed. Layer index order = array layer order: 0 grass, 1 dirt, 2 rock, 3 path, 4 sand, 5 snow.
//   terrain_origin / terrain_size = meta.json origin_m / size_m (sample: 0,0 / 200,200). Pixel-centre sampling matches uv = (world - origin)/size.
//   layer_albedo / layer_normal / layer_orm: Texture2DArray, 6 layers (albedo sRGB, normal OpenGL +Y, ORM R=AO G=rough B=height).
//   lscale[i] = metres per tile; height for blending = weight + ORM.B(height)*height_weight + bias; blend zone 2/blend_sharpness.
//   rock_* = single textures, triplanar where the mesh slope is between slope_start..slope_end degrees (D-41: cliffs > 40).
//   macro_tex = large-scale tileable greyscale noise to break tiling. Far distance blends a 0.21x scale sample.
// fx_quality global (0/1/2): 0 = no normal maps / far blend / rock normals.

global uniform int fx_quality;
global uniform float wetness;

uniform sampler2D control_a : filter_linear, repeat_disable;
uniform sampler2D control_b : filter_linear, repeat_disable;
uniform vec2 terrain_origin = vec2(0.0, 0.0);
uniform vec2 terrain_size = vec2(200.0, 200.0);

uniform sampler2DArray layer_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2DArray layer_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2DArray layer_orm : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 layer_scale_a = vec3(3.0, 3.0, 3.0);
uniform vec3 layer_scale_b = vec3(3.0, 3.0, 3.0);
uniform vec3 layer_height_bias_a = vec3(0.0);
uniform vec3 layer_height_bias_b = vec3(0.0);
uniform float blend_sharpness : hint_range(1.0, 32.0) = 8.0; // blend zone = 2 / sharpness in height units
uniform float height_weight : hint_range(0.0, 2.0) = 0.8;
uniform float anti_noise_scale = 23.0;
uniform float detail_scale = 4.3;
uniform float detail_strength : hint_range(0.0, 2.0) = 0.6;
uniform float detail_fade_start = 8.0;
uniform float detail_fade_end = 24.0;
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;

uniform sampler2D rock_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_orm : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float rock_scale = 4.0;
uniform float slope_start : hint_range(0.0, 90.0) = 38.0;
uniform float slope_end : hint_range(0.0, 90.0) = 48.0;
uniform float triplanar_sharpness : hint_range(1.0, 16.0) = 4.0;

uniform sampler2D macro_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float macro_scale = 60.0;
uniform float macro_strength : hint_range(0.0, 1.0) = 0.35;
uniform float far_blend_start = 40.0;
uniform float far_blend_end = 120.0;
uniform float far_scale_mul = 0.21;

varying vec3 w_pos;
varying vec3 w_nrm;
varying float v_dist;

void vertex() {
	w_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	w_nrm = normalize(mat3(MODEL_MATRIX) * NORMAL);
	v_dist = distance(w_pos, CAMERA_POSITION_WORLD);
}

vec3 planar_normal(vec3 tn, vec3 n) {
	vec3 t = normalize(vec3(1.0, 0.0, 0.0) - n * n.x);
	vec3 b = cross(n, t);
	return normalize(t * tn.x + b * tn.y + n * tn.z);
}

vec3 unpack_n(vec3 c) {
	vec3 n = c * 2.0 - 1.0;
	n.xy *= normal_strength;
	return normalize(n);
}

void fragment() {
	vec2 cuv = clamp((w_pos.xz - terrain_origin) / terrain_size, vec2(0.0), vec2(1.0));
	vec4 ca = texture(control_a, cuv);
	vec4 cb = texture(control_b, cuv);
	float wts[6] = float[6](ca.r, ca.g, ca.b, ca.a, cb.r, cb.g);
	float lscale[6] = float[6](layer_scale_a.x, layer_scale_a.y, layer_scale_a.z, layer_scale_b.x, layer_scale_b.y, layer_scale_b.z);
	float lbias[6] = float[6](layer_height_bias_a.x, layer_height_bias_a.y, layer_height_bias_a.z, layer_height_bias_b.x, layer_height_bias_b.y, layer_height_bias_b.z);
	float sum = 0.0;
	for (int i = 0; i < 6; i++) {
		sum += wts[i];
	}
	for (int i = 0; i < 6; i++) {
		wts[i] = sum > 0.001 ? wts[i] / sum : (i == 0 ? 1.0 : 0.0);
	}

	float far = smoothstep(far_blend_start, far_blend_end, v_dist);
	float near = 1.0 - smoothstep(detail_fade_start, detail_fade_end, v_dist);
	float anti_mix = smoothstep(0.35, 0.65, texture(macro_tex, w_pos.xz / anti_noise_scale + vec2(0.3, 0.7)).r);
	mat2 anti_rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	vec3 alb[6];
	vec3 orm[6];
	vec3 nrm[6];
	float hts[6];
	float hmax = 0.0;
	for (int i = 0; i < 6; i++) {
		alb[i] = vec3(0.0);
		orm[i] = vec3(1.0, 0.8, 0.0);
		nrm[i] = vec3(0.5, 0.5, 1.0);
		hts[i] = 0.0;
		if (wts[i] > 0.001) {
			vec2 uv = w_pos.xz / lscale[i];
			float li = float(i);
			alb[i] = texture(layer_albedo, vec3(uv, li)).rgb;
			orm[i] = texture(layer_orm, vec3(uv, li)).rgb;
			if (fx_quality > 0) {
				nrm[i] = texture(layer_normal, vec3(uv, li)).rgb;
				// anti-tiling: rotated + offset second sample, blended by low-frequency noise
				vec2 uv2 = anti_rot * uv * 0.83 + vec2(0.37, 0.61);
				vec3 a2 = texture(layer_albedo, vec3(uv2, li)).rgb;
				vec3 o2 = texture(layer_orm, vec3(uv2, li)).rgb;
				vec3 n2 = texture(layer_normal, vec3(uv2, li)).rgb;
				n2.xy = vec2(0.5) + (n2.xy - 0.5) * anti_rot;
				alb[i] = mix(alb[i], a2, anti_mix);
				orm[i] = mix(orm[i], o2, anti_mix);
				nrm[i] = mix(nrm[i], n2, anti_mix);
				if (near > 0.0) {
					vec2 nd = texture(layer_normal, vec3(uv * detail_scale, li)).rg - 0.5;
					nrm[i].xy += nd * detail_strength * near;
				}
				if (far > 0.0) {
					alb[i] = mix(alb[i], texture(layer_albedo, vec3(uv * far_scale_mul, li)).rgb, far * 0.6);
				}
			}
			hts[i] = wts[i] + orm[i].b * height_weight + lbias[i];
			hmax = max(hmax, hts[i]);
		}
	}
	float tot = 0.0;
	vec3 col = vec3(0.0);
	vec3 o = vec3(0.0);
	vec3 tn = vec3(0.0);
	for (int i = 0; i < 6; i++) {
		if (wts[i] > 0.001) {
			float b = max(hts[i] - hmax + 2.0 / blend_sharpness, 0.0);
			tot += b;
			col += alb[i] * b;
			o += orm[i] * b;
			tn += (nrm[i] * 2.0 - 1.0) * b;
		}
	}
	tot = max(tot, 0.0001);
	col /= tot;
	o /= tot;
	tn = tn / tot;
	tn.xy *= normal_strength;
	vec3 nrm_world = planar_normal(normalize(vec3(tn.xy, max(tn.z, 0.05))), normalize(w_nrm));

	float slope = degrees(acos(clamp(w_nrm.y, -1.0, 1.0)));
	float rock = smoothstep(slope_start, slope_end, slope);
	if (rock > 0.001) {
		vec3 bw = pow(abs(w_nrm), vec3(triplanar_sharpness));
		bw /= (bw.x + bw.y + bw.z);
		vec3 p = w_pos / rock_scale;
		vec3 ra = texture(rock_albedo, p.zy).rgb * bw.x + texture(rock_albedo, p.xz).rgb * bw.y + texture(rock_albedo, p.xy).rgb * bw.z;
		vec3 ro = texture(rock_orm, p.zy).rgb * bw.x + texture(rock_orm, p.xz).rgb * bw.y + texture(rock_orm, p.xy).rgb * bw.z;
		col = mix(col, ra, rock);
		o = mix(o, ro, rock);
		if (fx_quality > 0) {
			vec3 nx = unpack_n(texture(rock_normal, p.zy).rgb);
			vec3 ny = unpack_n(texture(rock_normal, p.xz).rgb);
			vec3 nz = unpack_n(texture(rock_normal, p.xy).rgb);
			vec3 sgn = sign(w_nrm);
			vec3 wx = vec3(nx.z * sgn.x, nx.y, -nx.x * sgn.x);
			vec3 wy = vec3(ny.x, ny.z * sgn.y, ny.y);
			vec3 wz = vec3(nz.x, nz.y, nz.z * sgn.z);
			vec3 rn = normalize(wx * bw.x + wy * bw.y + wz * bw.z);
			nrm_world = normalize(mix(nrm_world, rn, rock));
		}
	}

	float m = texture(macro_tex, w_pos.xz / macro_scale).r;
	float m2 = texture(macro_tex, w_pos.xz / (macro_scale * 0.31) + vec2(0.5)).r;
	col *= mix(1.0, m * 1.6 + 0.2, macro_strength);
	col *= mix(vec3(1.0), mix(vec3(0.95, 1.0, 0.93), vec3(1.04, 0.99, 0.95), m2), macro_strength);

	ALBEDO = col * (1.0 - 0.3 * wetness);
	AO = o.r;
	ROUGHNESS = mix(o.g, 0.25, 0.7 * wetness);
	METALLIC = 0.0;
	if (fx_quality > 0) {
		NORMAL = normalize((VIEW_MATRIX * vec4(nrm_world, 0.0)).xyz);
	}
}
