shader_type sky;
// Physically inspired sky (C-060): analytic Rayleigh/Mie single scattering, sun and moon discs, stars with a faint
// Milky Way, and three drifting painted cloud layers lit by the sun or moon. No textures; driven by SkyRig.
// The radiance (ambient/reflection) pass skips discs, stars and cloud detail and only greys the sky by coverage.

uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
uniform vec3 moon_dir = vec3(0.0, -1.0, 0.0);
uniform float night : hint_range(0.0, 1.0) = 0.0;       // star and moonlight weight
uniform float cover : hint_range(0.0, 1.0) = 0.35;      // cloud coverage
uniform float storm : hint_range(0.0, 1.0) = 0.0;       // overcast darkening of clouds and sky
uniform float flash : hint_range(0.0, 2.0) = 0.0;       // lightning
uniform vec2 cloud_offset = vec2(0.0);
uniform float exposure = 1.0;
uniform vec3 ground_tint = vec3(0.12, 0.13, 0.15);

const vec3 BETA_R = vec3(0.58, 1.35, 3.31);
const float BETA_M = 0.42;
const float K_R = 0.115;
const float K_M = 0.10;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float hash31(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm3(vec2 p) {
	float v = 0.5 * vnoise(p);
	p = p * 2.03 + 17.1;
	v += 0.25 * vnoise(p);
	p = p * 2.01 + 5.7;
	v += 0.125 * vnoise(p);
	return v / 0.875;
}

// Billowy cloud noise: four octaves, the second pair folded for puffy edges.
float fbm_cloud(vec2 p) {
	float v = 0.5 * vnoise(p);
	p = p * 2.02 + 17.1;
	v += 0.28 * vnoise(p);
	p = p * 2.03 + 5.7;
	v += 0.16 * abs(vnoise(p) * 2.0 - 1.0) * 0.6 + 0.06 * vnoise(p * 2.0);
	p = p * 2.01 + 9.3;
	v += 0.09 * vnoise(p);
	return clamp(v / 0.98, 0.0, 1.0);
}

float opt_len(float y) {
	return 1.0 / (max(y, 0.0) + 0.09);
}

float phase_mie(float mu) {
	const float g = 0.78;
	float d = 1.0 + g * g - 2.0 * g * mu;
	return (1.0 - g * g) / (12.566 * pow(d, 1.5));
}

// Sky radiance of view direction v for a sun direction s (daylight and twilight).
vec3 atmosphere(vec3 v, vec3 s) {
	float mu = dot(v, s);
	float ls = opt_len(max(s.y, -0.04));
	vec3 ext = BETA_R * K_R + vec3(BETA_M * K_M);
	vec3 sun_t = exp(-ext * ls * 0.8);
	float sun_up = smoothstep(-0.30, 0.10, s.y);
	float lv = opt_len(v.y);
	vec3 scat = (BETA_R * (0.75 * (1.0 + mu * mu)) * 0.0597 + vec3(BETA_M * phase_mie(mu) * 3.2));
	vec3 col = scat * sun_t * (1.0 - exp(-(BETA_R * K_R * 1.6 + BETA_M * K_M) * lv));
	col *= 5.2 * sun_up;
	// twilight glow: the high atmosphere still catches sunlight after sunset
	float tw = smoothstep(-0.28, 0.0, s.y) * (1.0 - smoothstep(0.0, 0.22, s.y));
	float toward = pow(max(mu, 0.0), 2.0) * exp(-max(v.y, 0.0) * 3.0);
	col += vec3(1.0, 0.42, 0.2) * tw * toward * 0.9;
	col += vec3(0.05, 0.09, 0.2) * tw * (0.6 + 0.4 * max(v.y, 0.0));
	return col;
}

vec3 starfield(vec3 v) {
	vec3 q = v * 85.0;
	vec3 id = floor(q);
	vec3 f = fract(q) - 0.5;
	float h = hash31(id);
	vec3 off = vec3(hash31(id + 7.1), hash31(id + 13.7), hash31(id + 3.9)) - 0.5;
	float d = length(f - off * 0.55);
	float s = step(0.986, h) * smoothstep(0.30, 0.0, d);
	float tw = 0.78 + 0.22 * sin(TIME * (2.0 + h * 5.0) + h * 80.0);
	vec3 tint = mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.88, 0.7), fract(h * 91.7));
	float band = exp(-pow(dot(v, normalize(vec3(0.35, 0.78, 0.52))) * 4.5, 2.0));
	float dust = fbm3(v.xz * 6.0 / (abs(v.y) + 0.4)) * band;
	return tint * s * tw * (0.8 + 2.4 * (h - 0.986) * 70.0 * 0.05) + vec3(0.30, 0.34, 0.5) * dust * 0.10;
}

vec3 moon_disc(vec3 v, vec3 m, out float glow) {
	float mu = dot(v, m);
	glow = pow(max(mu, 0.0), 90.0) * 0.20 + pow(max(mu, 0.0), 700.0) * 0.5;
	const float R = 0.036;
	if (mu < cos(R * 1.05)) {
		return vec3(0.0);
	}
	vec3 up = abs(m.y) > 0.95 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
	vec3 t = normalize(cross(up, m));
	vec3 b = cross(m, t);
	vec2 l = vec2(dot(v, t), dot(v, b)) / R;
	float r2 = dot(l, l);
	float edge = 1.0 - smoothstep(0.92, 1.0, r2);
	vec3 n = vec3(l, sqrt(max(1.0 - r2, 0.0)));
	float lit = smoothstep(-0.35, 0.55, dot(n, normalize(vec3(0.55, 0.25, 0.8))));
	float maria = vnoise(l * 2.6 + 4.0) * 0.55 + vnoise(l * 6.0) * 0.25;
	vec3 surf = mix(vec3(0.55, 0.58, 0.66), vec3(0.95, 0.94, 0.88), 1.0 - maria * 0.7);
	return surf * (0.12 + lit) * edge;
}

void sky() {
	vec3 v = EYEDIR;
	vec3 s = normalize(sun_dir);
	vec3 col = atmosphere(v, s);
	// below the horizon: haze fades into the ground tint
	float horizon = smoothstep(-0.12, 0.015, v.y);
	vec3 haze = atmosphere(normalize(vec3(v.x, 0.01, v.z)), s);
	col = mix(mix(haze * 0.6, ground_tint * (0.2 + 0.8 * length(haze)), 0.55), col, horizon);
	float moon_light = night * 0.55;
	col += vec3(0.020, 0.032, 0.075) * moon_light * (0.5 + 0.5 * max(v.y, 0.0));

	float overcast = smoothstep(0.55, 1.0, cover);
	vec3 grey = vec3(dot(col, vec3(0.33)));
	col = mix(col, grey * mix(0.85, 0.42, storm), overcast * 0.75);

	if (AT_CUBEMAP_PASS) {
		COLOR = col * exposure;
	} else {
		float sun_vis = smoothstep(-0.02, 0.04, v.y);
		// clouds: three layers on a perspective plane, drifting with the wind
		float up = max(v.y, 0.0);
		vec2 uv = v.xz / (up + 0.14);
		float fade = smoothstep(0.015, 0.20, v.y);
		vec3 lcol = exp(-(BETA_R * K_R + vec3(BETA_M * K_M)) * opt_len(max(s.y, -0.04)) * 0.75) * smoothstep(-0.22, 0.08, s.y);
		vec3 moon_c = vec3(0.30, 0.38, 0.62) * night;
		vec3 light_c = lcol * 1.9 + moon_c * 0.38;
		vec3 shade_c = (col + vec3(0.05)) * mix(0.55, 0.30, storm) + moon_c * 0.15;
		vec2 sdir = normalize(s.xz + 0.0001) * 0.05;

		float alpha = 0.0;
		vec3 ccol = vec3(0.0);
		for (int i = 0; i < 2; i++) {
			float fi = float(i);
			float sc = mix(2.1, 3.4, fi) * mix(1.0, 0.3, overcast);
			vec2 p = uv * sc + cloud_offset * mix(0.8, 1.6, fi) + fi * 31.7;
			float n = fbm_cloud(p);
			float thr = 1.0 - cover * mix(0.95, 0.8, fi);
			float d = smoothstep(thr, thr + 0.16, n);
			float n2 = fbm_cloud(p + sdir * 1.6);
			float lit = clamp(0.62 + (n - n2) * 3.2 * (1.0 - overcast * 0.9) - d * 0.2 - (n - thr) * 0.35 * (1.0 - overcast * 0.8), 0.22, 1.0);
			lit = mix(lit, 0.58 + 0.2 * vnoise(p * 0.18 + 3.0), overcast * 0.6);
			vec3 c = mix(shade_c, light_c, lit * mix(1.0, 0.72, overcast));
			c = mix(c, vec3(dot(c, vec3(0.33))) * mix(0.95, 0.42, storm), overcast * 0.8);
			c += light_c * pow(max(dot(v, s), 0.0), 18.0) * (1.0 - d) * 0.5;
			float a = d * fade * (0.95 - 0.15 * fi);
			ccol = mix(ccol, c, a);
			alpha = alpha + a * (1.0 - alpha);
		}
		float cir = fbm3(uv * vec2(1.6, 4.5) + cloud_offset * 2.4 + 71.0);
		float cd = smoothstep(0.58, 0.9, cir) * 0.35 * fade * (1.0 - cover * 0.6);
		ccol = mix(ccol, light_c + shade_c * 0.5, cd * (1.0 - alpha));
		alpha = alpha + cd * (1.0 - alpha);

		vec3 body = vec3(0.0);
		float sd = smoothstep(0.99935, 0.99975, dot(v, s));
		float glow = pow(max(dot(v, s), 0.0), 260.0) * 0.3 + pow(max(dot(v, s), 0.0), 26.0) * 0.032;
		body += (sd * 6.0 + glow) * lcol * sun_vis;
		float mglow;
		vec3 moon = moon_disc(v, normalize(moon_dir), mglow);
		body += (moon * 1.05 + vec3(0.55, 0.65, 0.9) * mglow * 0.6) * night * sun_vis;
		body += starfield(v) * smoothstep(0.7, 1.0, night) * sun_vis * (1.0 - overcast);
		col += body * (1.0 - alpha * 0.92);
		col = mix(col, ccol, alpha);
		col += vec3(0.55, 0.6, 0.85) * flash * (0.15 + 0.6 * alpha) * horizon;
		COLOR = col * exposure;
	}
}
