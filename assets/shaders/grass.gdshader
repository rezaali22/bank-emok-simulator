// Rumput: kartu rumpun ber-alpha dari helai foto (layer 3 atlas foliage_albedo = 4 strip 1024x256,
// tools/blender/build_foliage_textures.py). Dipakai scripts/world/grass_field.gd (MultiMesh per chunk).
// Mesh: UV.x 0..0.5 (setengah strip), UV.y 0 pangkal .. 1 ujung, UV2.x = index kartu dalam rumpun.
// INSTANCE_CUSTOM: r = strip (0..3), g = geser u (0 / 0.5), b = cermin (0 / 1). COLOR = warna instance.
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx, world_vertex_coords;

uniform sampler2DArray foliage_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float atlas_layer = 3.0;
uniform float strips = 4.0;
uniform float alpha_cut : hint_range(0.0, 1.0) = 0.42;
uniform float mip_alpha_boost : hint_range(0.0, 1.0) = 0.35;  // helai tipis tidak hilang saat mipmap
uniform vec3 tint : source_color = vec3(0.82, 0.88, 0.5);  // hijau zaitun natural, bukan limau
uniform vec3 color_root : source_color = vec3(0.07, 0.12, 0.03);  // pangkal rumpun rapat (teduh)
uniform vec3 color_dry : source_color = vec3(1.35, 1.15, 0.6);   // pengali warna petak rumput kering
uniform float patch_scale = 0.07;  // petak lebih kering / lebih rimbun (per m)
uniform float translucency : hint_range(0.0, 1.0) = 0.5;
uniform float wind_strength = 0.06;
uniform float wind_speed = 1.3;
uniform vec2 wind_direction = vec2(0.8, 0.4);

// diisi grass_field.gd tiap frame
uniform vec3 focus = vec3(0.0);           // pusat LOD (pemain)
uniform float fade_start = 20.0;          // m: mulai mengecil ke tanah
uniform float fade_end = 26.0;            // m: hilang
uniform vec3 pusher = vec3(0.0, -100.0, 0.0);  // kaki pemain: rumput tersibak
uniform float push_radius = 0.55;

varying float tip;
varying vec3 w_pos;
varying flat vec3 v_pick;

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
	// kartu ke-k memakai strip berbeda agar satu rumpun tidak kembar
	v_pick = vec3(mod(INSTANCE_CUSTOM.r + UV2.x, strips), INSTANCE_CUSTOM.g, INSTANCE_CUSTOM.b);
	vec3 origin = MODEL_MATRIX[3].xyz;
	float grow = 1.0 - smoothstep(fade_start, fade_end, distance(origin.xz, focus.xz));
	vec3 wp = origin + (VERTEX - origin) * grow;

	float t = TIME * wind_speed;
	float gust = 0.6 + 0.4 * sin(t * 0.37 + wp.x * 0.05);
	float sway = sin(t + wp.x * 0.45 + wp.z * 0.3) * 0.6 + sin(t * 2.1 + wp.x * 1.3 - wp.z * 0.9) * 0.4;
	vec3 off = vec3(wind_direction.x, 0.0, wind_direction.y) * (sway * gust * wind_strength);
	vec2 away = wp.xz - pusher.xz;
	float push = (1.0 - smoothstep(push_radius * 0.3, push_radius, length(away)))
		* (1.0 - step(1.0, abs(origin.y - pusher.y)));
	off += vec3(normalize(away + vec2(1e-4, 0.0)).x, -0.6, normalize(away + vec2(1e-4, 0.0)).y) * (push * 0.2);
	VERTEX = wp + off * (tip * tip);
	w_pos = VERTEX;
	// normal condong ke atas: rumpun diterangi seperti hamparan, tidak belang per kartu
	NORMAL = normalize(mix(NORMAL, vec3(0.0, 1.0, 0.0), 0.6));
}

void fragment() {
	float u = v_pick.y + (v_pick.z > 0.5 ? 0.5 - UV.x : UV.x);
	float v = (v_pick.x + 1.0 - mix(0.004, 0.996, UV.y)) / strips;
	vec3 uvw = vec3(clamp(u, 0.001, 0.999), v, atlas_layer);
	vec4 tex = texture(foliage_albedo, uvw);
	vec2 size = vec2(textureSize(foliage_albedo, 0).xy);
	vec2 dx = dFdx(uvw.xy * size);
	vec2 dy = dFdy(uvw.xy * size);
	float lod = max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy))));
	// ujung kiri/kanan kartu dirontokkan acak per lajur helai: tepi rumpun tidak berupa garis lurus
	float edge = min(UV.x, 0.5 - UV.x) * 2.0;
	float h = fract(sin(floor(u * 170.0) * 91.7) * 43758.5453);
	ALPHA = tex.a * (1.0 + lod * mip_alpha_boost) * step(h * 0.35, edge);
	ALPHA_SCISSOR_THRESHOLD = alpha_cut;

	float patch_ = vnoise(w_pos.xz * patch_scale) * 0.7 + vnoise(w_pos.xz * patch_scale * 3.1) * 0.3;
	vec3 c = tex.rgb * tint * COLOR.rgb;
	c = mix(c, c * color_dry, smoothstep(0.5, 0.85, patch_) * 0.7);  // petak kekuningan
	c *= mix(0.82, 1.06, smoothstep(0.2, 0.6, patch_));
	c = mix(color_root, c, smoothstep(0.0, 0.6, tip));
	ALBEDO = c;
	ROUGHNESS = 0.7;
	SPECULAR = 0.25;
	BACKLIGHT = c * translucency;
	AO = mix(0.35, 1.0, smoothstep(0.0, 0.7, tip));
	AO_LIGHT_AFFECT = 0.6;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;  // normal hamparan tetap ke atas di kedua sisi kartu
	}
}
