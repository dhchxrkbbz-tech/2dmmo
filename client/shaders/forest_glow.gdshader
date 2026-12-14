shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Mushrooms and glow props (C-071a): vertex colour rgb = albedo, a = glow amount. Procedural fibres / mottling from UV.
uniform float emit : hint_range(0.0, 8.0) = 2.0;
uniform float pulse : hint_range(0.0, 1.0) = 0.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	float fib = 0.82 + 0.18 * sin(UV.x * 90.0 + sin(UV.y * 18.0) * 2.0);
	float mott = 0.75 + 0.5 * vnoise(UV * vec2(40.0, 30.0));
	vec3 c = COLOR.rgb * fib * mott;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALBEDO = c * mix(0.85, 1.0, COLOR.a);
	ROUGHNESS = mix(0.85, 0.4, COLOR.a);
	NORMAL_MAP_DEPTH = 1.0;
	float p = 1.0 - pulse * 0.25 + pulse * 0.25 * sin(TIME * 1.3 + NODE_POSITION_WORLD.x * 3.0);
	EMISSION = (c * COLOR.a * emit + COLOR.rgb * fres * COLOR.a * 1.2) * p;
}
