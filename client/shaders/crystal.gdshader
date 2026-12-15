shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Island crystals (C-079): translucent-looking without real transparency. Vertex colour rgb = hue, a = height along the crystal
// (0 base .. 1 tip). Inner emission gradient (brighter at the tips), fresnel rim, soft internal veins, slow breathing pulse.
uniform float emit : hint_range(0.0, 6.0) = 1.1;
uniform float tip_boost : hint_range(0.0, 6.0) = 1.5;
uniform float rim_power : hint_range(0.5, 8.0) = 2.4;
uniform float rim_emit : hint_range(0.0, 4.0) = 0.9;
uniform vec3 core_color : source_color = vec3(0.45, 1.0, 0.85);
uniform float pulse : hint_range(0.0, 0.5) = 0.12;

instance uniform float fade_out : hint_range(0.0, 1.0) = 0.0;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float t = clamp(COLOR.a, 0.0, 1.0);
	vec3 hue = COLOR.rgb;
	float ndv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fres = pow(1.0 - ndv, rim_power);
	float vein = 0.5 + 0.5 * sin(wpos.y * 9.0 + sin(wpos.x * 5.0 + wpos.z * 7.0) * 2.0);
	float inner = pow(t, 1.6);
	float depth = 0.55 + 0.45 * ndv;
	float p = 1.0 - pulse + pulse * sin(TIME * 0.9 + NODE_POSITION_WORLD.x * 1.7 + NODE_POSITION_WORLD.z * 1.3);
	ALBEDO = hue * 0.28;
	ROUGHNESS = 0.14;
	SPECULAR = 0.85;
	METALLIC = 0.0;
	BACKLIGHT = hue * 0.35;
	vec3 body = hue * emit * (0.22 + tip_boost * inner) * depth * (0.8 + 0.2 * vein);
	vec3 rim = core_color * fres * rim_emit * (0.35 + 0.65 * inner);
	EMISSION = (body + rim) * p * (1.0 - fade_out);
}
