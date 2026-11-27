// Goyang angin vegetasi (foliage.gdshader, bark.gdshader). sway = bobot per vertex (UV2.y, lihat
// tools/blender/bemok/foliage.py): 0 di pangkal batang, 1 di ujung daun.
uniform vec2 wind_dir = vec2(0.8, 0.6);
uniform float wind_strength = 0.06;  // m: ayunan tajuk
uniform float wind_speed = 1.0;
uniform float flutter = 0.012;       // m: getar daun

vec3 wind_offset(vec3 wp, float sway, float t) {
	t *= wind_speed;
	float ph = dot(wp.xz, vec2(0.071, 0.053));  // fase berubah halus antar pohon
	float gust = sin(t * 0.8 + ph) * 0.6 + sin(t * 1.9 + ph * 1.7) * 0.3 + 0.35;
	vec3 o = vec3(wind_dir.x, 0.0, wind_dir.y) * (gust * wind_strength);
	o += vec3(sin(t * 6.1 + dot(wp, vec3(2.3, 1.9, 2.9))),
		sin(t * 5.3 + dot(wp, vec3(1.7, 2.9, 2.1))) * 0.6,
		cos(t * 6.7 + dot(wp, vec3(2.7, 2.1, 1.3)))) * flutter;
	return o * sway;
}
