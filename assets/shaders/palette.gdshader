// Material bersama semua aset (M_Palette).
// - Warna dasar dari palette.png (UV ke tengah sel), palette_pbr.png: R = jenis permukaan * 16,
//   G = roughness, B = metallic (lihat tools/blender/bemok/palette.py MATERIAL).
// - Permukaan bangunan & tanah memakai tekstur foto PBR (Poly Haven, CC0) dari Texture2DArray,
//   diproyeksikan di ruang dunia mengikuti arah permukaan (tanpa UV): dinding tegak, genteng mengikuti
//   lereng atap, tanah dari atas. Dinding plester diberi warna cat dari palet.
// - Procedural: marka jalan, dedaunan, air, noda kaki dinding.
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://assets/shaders/surface_layers.gdshaderinc"

uniform sampler2D palette : source_color, filter_nearest_mipmap;
uniform sampler2D palette_pbr : hint_default_black, filter_nearest_mipmap;
uniform sampler2D detail_noise : hint_default_white, filter_linear_mipmap, repeat_enable;
// noise seluler (tepi sel ~0): gugus daun
uniform sampler2D cell_noise : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2DArray surf_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray surf_normal : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform float detail_scale = 0.4;
uniform float albedo_variation : hint_range(0.0, 0.5) = 0.16;
uniform float roughness_variation : hint_range(0.0, 0.5) = 0.15;
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;
uniform float grime_height = 0.9;  // noda tanah/hujan di kaki dinding (m)
// tanah berumput (id 10): foto leafy_grass penuh serasah cokelat -> diwarnai hijau rumput (pengali warna
// palet grass/grass_dark), sedikit gelap karena teduh di bawah rumpun grass_field
uniform vec3 lawn_tint : source_color = vec3(0.27, 0.34, 0.14);
uniform float lawn_tint_amount : hint_range(0.0, 1.0) = 1.0;

uniform float water_scale = 0.09;
uniform float water_speed = 0.035;
uniform float water_strength = 0.45;
uniform float water_darken : hint_range(0.0, 1.0) = 0.7;

varying vec3 w_pos;
varying vec3 w_nrm;

void vertex() {
	w_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	w_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float tri_noise(vec3 p, vec3 n) {
	vec3 w = pow(abs(n), vec3(4.0));
	w /= (w.x + w.y + w.z);
	return texture(detail_noise, p.zy).r * w.x
		+ texture(detail_noise, p.xz).r * w.y
		+ texture(detail_noise, p.xy).r * w.z;
}

float tri_cell(vec3 p, vec3 n) {
	vec3 w = pow(abs(n), vec3(4.0));
	w /= (w.x + w.y + w.z);
	return texture(cell_noise, p.zy).r * w.x
		+ texture(cell_noise, p.xz).r * w.y
		+ texture(cell_noise, p.xy).r * w.z;
}

// warna sel palet (baris, kolom)
vec3 pal(float row, float col) {
	return texture(palette, vec2((col + 0.5) / 8.0, (row + 0.5) / 8.0)).rgb;
}

float luma(vec3 c) {
	return dot(c, vec3(0.2126, 0.7152, 0.0722));
}

float water_height(vec2 p, float t) {
	vec2 a = p * water_scale + vec2(t, t * 0.6) * water_speed;
	vec2 b = p * water_scale * 2.3 - vec2(t * 0.7, -t) * water_speed;
	return texture(detail_noise, a).r * 0.6 + texture(detail_noise, b).r * 0.4;
}

// jenis permukaan -> layer tekstur & seberapa kuat diwarnai palet (0 = warna foto asli)
void surface_layer(int id, out int layer, out float tint) {
	layer = -1;
	tint = 0.0;
	if (id == 1) { layer = SURF_ROOF; tint = 0.25; }
	else if (id == 2) { layer = SURF_PLASTER; tint = 1.0; }
	else if (id == 3) { layer = SURF_WOOD; tint = 0.6; }
	else if (id == 4) { layer = SURF_STONE; tint = 0.0; }
	else if (id == 5) { layer = SURF_METAL; tint = 0.35; }
	else if (id == 6) { layer = SURF_PAVING; tint = 0.0; }
	else if (id == 7) { layer = SURF_METAL; tint = 1.0; }
	else if (id == 8) { layer = SURF_ASPHALT; tint = 0.0; }
	else if (id == 10) { layer = SURF_GRASS; tint = 0.35; }
	else if (id == 11) { layer = SURF_DIRT; tint = 0.0; }
	else if (id == 13) { layer = SURF_BAMBOO; tint = 0.0; }
}

void fragment() {
	vec3 base = texture(palette, UV).rgb;
	vec3 pbr = texture(palette_pbr, UV).rgb;
	int mat_id = int(floor(pbr.r * 255.0 / 16.0 + 0.01));

	float n_big = tri_noise(w_pos * detail_scale, w_nrm);
	float n = n_big * 0.55 + tri_noise(w_pos * detail_scale * 5.0, w_nrm) * 0.45;
	float amount = smoothstep(0.2, 0.6, pbr.g);
	vec3 albedo = base * mix(1.0, mix(1.0 - albedo_variation, 1.0 + albedo_variation, n), amount);
	float rough = clamp(pbr.g + (n - 0.5) * roughness_variation * amount, 0.02, 1.0);
	float ao = 1.0;
	vec3 wn = w_nrm;
	bool bent = false;

	int layer;
	float tint;
	surface_layer(mat_id, layer, tint);
	if (layer >= 0) {
		// bingkai proyeksi: B = arah naik di bidang permukaan, T = B x N (tangan kanan, T x B = N)
		vec3 N = w_nrm;
		vec3 T;
		vec3 B;
		if (abs(N.y) > 0.9) {
			T = vec3(1.0, 0.0, 0.0);
			B = normalize(cross(N, T));
		} else {
			B = normalize(vec3(0.0, 1.0, 0.0) - N * N.y);
			T = cross(B, N);
		}
		// v gambar ke bawah = turun lereng / ke bawah dinding
		vec2 uv = vec2(dot(w_pos, T), -dot(w_pos, B)) / SURF_SIZE[layer];
		vec4 a = texture(surf_albedo, vec3(uv, float(layer)));
		vec4 nm = texture(surf_normal, vec3(uv, float(layer)));
		bool ground = layer == SURF_GRASS || layer == SURF_DIRT || layer == SURF_ASPHALT;
		if (ground) {
			// hindari pola ulang yang terlihat: campur dengan sampel kedua berskala & berputar beda
			vec2 uv2 = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * uv * 0.43 + 0.37;
			float m = smoothstep(0.4, 0.6, n_big);
			a = mix(a, texture(surf_albedo, vec3(uv2, float(layer))), m);
			nm = mix(nm, texture(surf_normal, vec3(uv2, float(layer))), m);
		}
		if (layer == SURF_GRASS) {
			base *= lawn_tint;
			tint = lawn_tint_amount;
		}
		vec3 tinted = base * (luma(a.rgb) / SURF_LUMA[layer]);
		albedo = mix(a.rgb, tinted, tint) * mix(0.92, 1.06, n_big);
		rough = a.a;
		ao = nm.b;
		vec2 nxy = (nm.rg * 2.0 - 1.0) * normal_strength;
		float nz = sqrt(max(1.0 - dot(nxy, nxy), 0.0));
		wn = normalize(T * nxy.x + B * nxy.y + N * nz);
		bent = true;
	}

	if (mat_id == 2 && abs(w_nrm.y) < 0.5) {
		// noda tanah di kaki dinding + bekas aliran hujan
		float foot = 1.0 - smoothstep(0.0, grime_height, w_pos.y - 0.05);
		float g = foot * (0.55 + 0.45 * n_big);
		float streak = texture(detail_noise, vec2(dot(w_pos.xz, normalize(vec2(-w_nrm.z, w_nrm.x) + 1e-4)) * 0.9,
			w_pos.y * 0.07)).r;
		float st = smoothstep(0.55, 0.8, streak) * smoothstep(0.4, 2.5, w_pos.y);
		albedo *= (1.0 - 0.28 * g) * (1.0 - 0.08 * st);
		albedo = mix(albedo, albedo * vec3(0.92, 0.86, 0.78), 0.5 * g);
	} else if (mat_id == 9) {
		// cat marka mengelupas memperlihatkan aspal
		vec2 q = w_pos.xz;
		float chip = texture(detail_noise, q * 1.6).r * 0.6 + texture(detail_noise, q * 0.3).r * 0.4;
		float worn = smoothstep(0.56, 0.66, chip);
		albedo = mix(albedo, pal(5.0, 0.0) * 0.6, worn * 0.7);
		rough = mix(0.6, 0.9, worn);
	} else if (mat_id == 12) {
		// gugus daun: tengah gugus terang, celah gelap, cahaya pecah (normal diacak), tembus cahaya
		float leaf = tri_cell(w_pos * 0.22, w_nrm) * 0.7 + tri_cell(w_pos * 0.53 + 0.3, w_nrm) * 0.3;
		float fine = tri_noise(w_pos * 3.0, w_nrm);
		albedo *= mix(0.5, 1.15, smoothstep(0.0, 0.45, leaf)) * mix(0.86, 1.12, fine);
		vec3 j = vec3(texture(detail_noise, w_pos.xy * 1.7).r, texture(detail_noise, w_pos.yz * 1.7 + 0.3).r,
			texture(detail_noise, w_pos.zx * 1.7 + 0.6).r) - 0.5;
		wn += j * 1.2;
		bent = true;
		rough = 0.72;
		BACKLIGHT = albedo * 0.4;
	}

	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = pbr.b;
	AO = ao;
	AO_LIGHT_AFFECT = 0.25;
	if (bent) {
		NORMAL = normalize((VIEW_MATRIX * vec4(normalize(wn), 0.0)).xyz);
	}

	if (mat_id == 15 && w_nrm.y > 0.9) {
		float e = 0.15;
		float hx = water_height(w_pos.xz + vec2(e, 0.0), TIME) - water_height(w_pos.xz - vec2(e, 0.0), TIME);
		float hz = water_height(w_pos.xz + vec2(0.0, e), TIME) - water_height(w_pos.xz - vec2(0.0, e), TIME);
		vec3 wv = normalize(vec3(-hx * water_strength, 1.0, -hz * water_strength));
		NORMAL = normalize((VIEW_MATRIX * vec4(wv, 0.0)).xyz);
		ALBEDO = base * water_darken;
		ROUGHNESS = pbr.g;
		SPECULAR = 0.6;
	}
}
