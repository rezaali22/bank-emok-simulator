// Rumput: helai dua sisi, gradasi pangkal-ujung, goyang angin ruang-dunia, translusen.
// Dipakai oleh scripts/world/grass_field.gd (MultiMesh). UV.y = 0 pangkal, 1 ujung.
// COLOR = warna instance x warna helai (helai kering lebih kuning).
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform vec3 color_root : source_color = vec3(0.17, 0.30, 0.09);
uniform vec3 color_tip : source_color = vec3(0.55, 0.72, 0.30);
uniform vec3 color_dry : source_color = vec3(0.78, 0.74, 0.42);
uniform float patch_scale = 0.07;  // petak rumput lebih kering / lebih rimbun (per m)
uniform float wind_strength = 0.09;
uniform float wind_speed = 1.3;
uniform vec2 wind_direction = vec2(0.8, 0.4);

varying float tip;
varying vec3 w_pos;

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = fract(sin(dot(i, vec2(127.1, 311.7))) * 43758.5453);
	float b = fract(sin(dot(i + vec2(1.0, 0.0), vec2(127.1, 311.7))) * 43758.5453);
	float c = fract(sin(dot(i + vec2(0.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
	float d = fract(sin(dot(i + vec2(1.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void vertex() {
	tip = UV.y;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	w_pos = wp;
	float t = TIME * wind_speed;
	float gust = 0.6 + 0.4 * sin(t * 0.37 + wp.x * 0.05);
	float sway = sin(t + wp.x * 0.45 + wp.z * 0.3) * 0.6 + sin(t * 2.1 + wp.x * 1.3 - wp.z * 0.9) * 0.4;
	vec3 offset = vec3(wind_direction.x, 0.0, wind_direction.y) * sway * gust * wind_strength * tip * tip;
	VERTEX += (inverse(MODEL_MATRIX) * vec4(offset, 0.0)).xyz;
	// normal condong ke atas: rumput terlihat lembut, tidak berkedip saat berputar
	NORMAL = normalize(mix(NORMAL, vec3(0.0, 1.0, 0.0), 0.65));
}

void fragment() {
	float patch_ = vnoise(w_pos.xz * patch_scale) * 0.7 + vnoise(w_pos.xz * patch_scale * 3.1) * 0.3;
	vec3 tip_col = mix(color_tip, color_dry, smoothstep(0.55, 0.85, patch_) * 0.7);
	vec3 c = mix(color_root, tip_col, smoothstep(0.0, 0.9, tip)) * COLOR.rgb;
	c *= mix(0.85, 1.05, smoothstep(0.2, 0.6, patch_));
	ALBEDO = c;
	ROUGHNESS = 0.8;
	SPECULAR = 0.25;
	BACKLIGHT = c * 0.55;
	AO = mix(0.25, 1.0, tip);
	AO_LIGHT_AFFECT = 0.5;
}
