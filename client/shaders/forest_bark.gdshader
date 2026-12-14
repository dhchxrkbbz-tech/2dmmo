shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Forest bark / moss (C-071a). UV is conformal tile space from forest_core.py (about 2.6 m per tile on the trunk).
// Vertex colour: R = baked AO / tint, G = moss amount, B = variation. Bark height (ORM.B) decides where moss settles.
uniform sampler2D bark_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D bark_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D bark_orm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_orm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float moss_uv = 1.1;
uniform float moss_world = 0.55;
uniform float moss_only : hint_range(0.0, 1.0) = 0.0;
uniform vec3 tint : source_color = vec3(1.15, 1.2, 1.2);
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;
uniform float detail_fade = 14.0;
uniform float detail_scale = 5.3;

varying float vdist;
varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = (MODEL_NORMAL_MATRIX * NORMAL);
	vdist = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
}

void fragment() {
	vec2 uv = UV;
	float low = texture(moss_orm, uv * 0.043 + vec2(0.31, 0.62)).b;
	float mix_b = smoothstep(0.38, 0.62, low);
	vec2 uv2 = uv * 0.61 + vec2(0.37, 0.11);
	vec4 a1 = texture(bark_albedo, uv);
	vec4 a2 = texture(bark_albedo, uv2);
	vec3 n1 = texture(bark_normal, uv).rgb;
	vec3 n2 = texture(bark_normal, uv2).rgb;
	vec3 o1 = texture(bark_orm, uv).rgb;
	vec3 o2 = texture(bark_orm, uv2).rgb;
	vec3 ba = mix(a1.rgb, a2.rgb, mix_b);
	vec3 bn = mix(n1, n2, mix_b);
	vec3 bo = mix(o1, o2, mix_b);
	vec3 wn = abs(normalize(wnrm));
	wn = pow(wn, vec3(4.0));
	wn /= (wn.x + wn.y + wn.z);
	vec3 ps = wpos * moss_world;
	vec3 ma = texture(moss_albedo, ps.zy).rgb * wn.x + texture(moss_albedo, ps.xz).rgb * wn.y + texture(moss_albedo, ps.xy).rgb * wn.z;
	vec2 duv = uv * detail_scale + vec2(0.13, 0.71);
	float dfade = 1.0 - smoothstep(detail_fade * 0.5, detail_fade * 2.0, vdist);
	vec3 dn = texture(bark_normal, duv).rgb * 2.0 - 1.0;
	float dh = texture(bark_orm, duv).b;
	vec2 muv = wn.y > 0.5 ? ps.xz : (wn.x > wn.z ? ps.zy : ps.xy);
	vec3 mn = texture(moss_normal, muv).rgb;
	vec3 mo = texture(moss_orm, muv).rgb;
	if (moss_only > 0.5) {
		ma = texture(moss_albedo, uv * moss_uv).rgb;
		mn = texture(moss_normal, uv * moss_uv).rgb;
		mo = texture(moss_orm, uv * moss_uv).rgb;
	}
	float m = COLOR.g;
	float up = clamp(normalize(wnrm).y, 0.0, 1.0);
	float n_lo = texture(moss_orm, wpos.xz * 0.05 + wpos.y * 0.03).b;
	float n_hi = texture(moss_orm, wpos.xz * 0.31 + wpos.y * 0.17).b;
	float crev = (0.55 - bo.b);
	float mt = m * 0.9 + up * 0.35 + crev * 0.9 + (n_lo - 0.5) * 0.9 + (n_hi - 0.5) * 0.5 + (mo.b - 0.5) * 0.3 - 0.62;
	mt *= step(0.02, m);
	float mm = smoothstep(0.0, 0.16, mt) * 0.85;
	mm = max(mm, moss_only);
	vec3 alb = mix(ba, ma * vec3(0.95, 0.9, 0.75), mm);
	float var = 0.82 + 0.36 * COLOR.b;
	alb *= var * tint;
	vec3 nn = normalize(mix(bn * 2.0 - 1.0, mn * 2.0 - 1.0, mm));
	nn.xy *= normal_strength;
	NORMAL_MAP = normalize(nn) * 0.5 + 0.5;
	ALBEDO = alb;
	ROUGHNESS = mix(bo.g, mo.g, mm);
	AO = clamp(mix(bo.r, mo.r, mm) * (0.25 + 0.75 * COLOR.r), 0.0, 1.0);
	AO_LIGHT_AFFECT = 0.6;
	SPECULAR = 0.25;
}
