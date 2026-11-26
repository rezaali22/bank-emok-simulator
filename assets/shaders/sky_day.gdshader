// Langit siang tropis: gradasi zenit-horizon, cakram matahari, awan cumulus dari noise.
// Statis (tanpa TIME) agar radiance/ambient tidak dihitung ulang tiap frame.
shader_type sky;

uniform vec3 zenith_color : source_color = vec3(0.14, 0.42, 0.80);
uniform vec3 horizon_color : source_color = vec3(0.76, 0.87, 0.95);
uniform vec3 below_color : source_color = vec3(0.62, 0.74, 0.84);
uniform sampler2D cloud_noise : filter_linear_mipmap, repeat_enable;
uniform float cloud_coverage : hint_range(0.0, 1.0) = 0.48;
uniform float cloud_softness : hint_range(0.01, 0.5) = 0.18;
uniform float cloud_scale = 0.22;

void sky() {
	vec3 d = EYEDIR;
	float h = d.y;
	vec3 col;
	if (h >= 0.0) {
		col = mix(horizon_color, zenith_color, pow(h, 0.55));
		vec2 uv = d.xz / (h + 0.12) * cloud_scale;
		float n = texture(cloud_noise, uv).r * 0.65 + texture(cloud_noise, uv * 2.7 + 0.37).r * 0.35;
		float c = smoothstep(1.0 - cloud_coverage, 1.0 - cloud_coverage + cloud_softness, n);
		c *= smoothstep(0.0, 0.12, h);
		vec3 cloud = mix(vec3(0.78, 0.82, 0.88), vec3(1.0), smoothstep(0.4, 0.9, n));
		col = mix(col, cloud, c * 0.92);
	} else {
		col = mix(horizon_color, below_color, pow(-h, 0.5));
	}
	if (LIGHT0_ENABLED && !AT_CUBEMAP_PASS) {  // cakram matahari hanya di latar, bukan di pantulan/ambient
		float s = dot(d, LIGHT0_DIRECTION);
		col += LIGHT0_COLOR * (smoothstep(0.9993, 0.9998, s) * 6.0 + pow(max(s, 0.0), 48.0) * 0.35);
	}
	COLOR = col;
}
