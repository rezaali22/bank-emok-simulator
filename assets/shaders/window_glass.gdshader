// Kaca jendela (M_Glass): pantulan langit (specular + SSR) + ruangan palsu di balik kaca (interior mapping:
// lantai keramik, dinding, pintu/lemari, foto, perabot, lampu), gorden tersibak berlipit & vitrase tipis.
// UV = posisi lokal 0..1 di bidang kaca (MeshBuilder.glass; glTF membalik v). Ukuran kaca (m) dipulihkan
// dari turunan layar; variasi tiap jendela/rumah dari hash posisi pusat kaca (tanpa data tambahan di mesh).
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D palette : source_color, filter_nearest_mipmap;  // warna gorden dari palet aset
uniform sampler2D detail_noise : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float interior_light : hint_range(0.0, 2.0) = 0.24;  // terang ruangan (emisi; siang)
uniform float glass_dirt : hint_range(0.0, 1.0) = 0.4;

varying vec3 w_pos;
varying vec3 w_nrm;

void vertex() {
	w_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	w_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float hash13(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}

// warna sel palet (baris, kolom), lihat tools/blender/bemok/palette.py. textureLod: dipanggil di percabangan.
vec3 pal(float row, float col) {
	return textureLod(palette, vec2((col + 0.5) / 8.0, (row + 0.5) / 8.0), 0.0).rgb;
}

// cat dinding ruangan (linear)
vec3 room_wall(float h) {
	vec3 c[5] = vec3[5](vec3(0.80, 0.72, 0.55), vec3(0.82, 0.82, 0.78), vec3(0.50, 0.70, 0.58),
		vec3(0.52, 0.64, 0.78), vec3(0.86, 0.62, 0.52));
	return c[int(h * 4.99)];
}

// kain gorden: curtain, hijab, cloth_purple, banner_blue, wall_white, yellow, tikar
vec3 curtain_color(float h) {
	vec2 rc[7] = vec2[7](vec2(3.0, 1.0), vec2(0.0, 2.0), vec2(7.0, 7.0), vec2(7.0, 6.0), vec2(6.0, 4.0),
		vec2(4.0, 4.0), vec2(3.0, 2.0));
	vec2 c = rc[int(h * 6.99)];
	return pal(c.x, c.y);
}

// Ruangan di balik kaca. Ruang lokal: x sepanjang kaca (m, 0 = tepi kiri), y = tinggi dunia,
// z = ke dalam (m, 0 = bidang kaca). W, H = ukuran kaca, y0 = tinggi tepi bawah kaca. Hasil = radiansi.
vec3 window_interior(vec3 ro, vec3 rd, float W, float H, float y0, float seed, float house) {
	float h1 = fract(seed * 13.7);
	float h2 = fract(seed * 71.3);
	float h3 = fract(seed * 191.1);
	float h4 = fract(seed * 337.9);
	float h5 = fract(seed * 533.3);
	float floor_y = y0 - 0.85;
	float ceil_y = max(floor_y + 2.8, y0 + H + 0.3);
	float left = -mix(0.5, 1.6, h1);
	float right = W + mix(0.5, 1.6, h2);
	float depth = mix(2.6, 4.2, h3);
	rd.z = max(rd.z, 0.02);
	float tx = abs(rd.x) < 1e-4 ? 1e4 : ((rd.x > 0.0 ? right : left) - ro.x) / rd.x;
	float ty = abs(rd.y) < 1e-4 ? 1e4 : ((rd.y > 0.0 ? ceil_y : floor_y) - ro.y) / rd.y;
	float tz = depth / rd.z;
	float t = min(tx, min(ty, tz));
	vec3 p = ro + rd * t;
	vec3 wall = room_wall(fract(house * 7.31));
	bool lamp_on = h5 > 0.72;
	vec3 col;
	float light;
	if (t == tz) {
		// dinding belakang: pintu/lemari kayu, bingkai foto, lis bawah
		col = wall;
		float dx0 = mix(left + 0.3, right - 1.2, h4);
		float fx = mix(left + 0.4, right - 0.9, fract(h4 + 0.5));
		float fy = floor_y + 1.65;
		if (p.x > dx0 && p.x < dx0 + 0.85 && p.y < floor_y + 2.05) {
			col = vec3(0.16, 0.09, 0.05);
		} else if (abs(p.x - fx) < 0.3 && abs(p.y - fy) < 0.22) {
			col = abs(p.x - fx) < 0.26 && abs(p.y - fy) < 0.18 ? vec3(0.35, 0.42, 0.3) : vec3(0.5, 0.36, 0.12);
		}
		col *= 0.6 + 0.4 * smoothstep(-0.02, 0.15, p.y - floor_y);
		light = 0.55;
	} else if (t == ty && rd.y < 0.0) {
		// lantai keramik 40 cm, terang dekat jendela
		vec2 q = vec2(p.x + seed * 9.0, p.z) / 0.4;
		vec2 g = abs(fract(q) - 0.5);
		vec3 tile = fract(house * 3.7) > 0.3 ? vec3(0.70, 0.64, 0.52) : vec3(0.48, 0.50, 0.52);
		tile *= 0.92 + 0.08 * hash13(vec3(floor(q), seed));
		col = mix(tile, tile * 0.55, step(0.46, max(g.x, g.y)));
		light = 0.75 + 0.5 * (1.0 - clamp(p.z / 1.5, 0.0, 1.0));
	} else if (t == ty) {
		// plafon + lampu TL
		col = vec3(0.78);
		light = 0.42;
		if (lamp_on && abs(p.x - (left + right) * 0.5) < 0.6 && abs(p.z - depth * 0.5) < 0.05) {
			return vec3(3.5, 3.4, 3.0) * interior_light;
		}
	} else {
		col = wall * 0.95;
		light = 0.6;
	}
	// perabot (sofa / lemari) menempel di dinding belakang: kotak sejajar sumbu
	vec3 bmin = vec3(mix(left + 0.1, right - 1.9, h2), floor_y, depth - mix(0.45, 0.8, h1));
	vec3 bmax = vec3(bmin.x + mix(1.0, 1.8, h3), floor_y + mix(0.75, 1.9, h4), depth + 0.1);
	vec3 inv = 1.0 / vec3(abs(rd.x) < 1e-5 ? 1e-5 : rd.x, abs(rd.y) < 1e-5 ? 1e-5 : rd.y, rd.z);
	vec3 tn = min((bmin - ro) * inv, (bmax - ro) * inv);
	vec3 tf = max((bmin - ro) * inv, (bmax - ro) * inv);
	float tin = max(max(tn.x, tn.y), tn.z);
	if (tin < min(min(tf.x, tf.y), tf.z) && tin > 0.0 && tin < t) {
		vec3 fc = h5 > 0.4 ? vec3(0.22, 0.13, 0.07) : curtain_color(fract(seed * 7.7)) * 0.7;
		col = fc * (tin == tn.y ? 1.0 : (tin == tn.z ? 0.8 : 0.6));
		p = ro + rd * tin;
		light = 0.55;
	}
	light *= mix(1.0, 0.45, clamp(p.z / depth, 0.0, 1.0)) * (lamp_on ? 1.5 : 1.0);
	return col * light * interior_light;
}

void fragment() {
	vec2 st = vec2(UV.x, 1.0 - UV.y);
	vec3 dpx = dFdx(w_pos);
	vec3 dpy = dFdy(w_pos);
	vec2 dsx = dFdx(st);
	vec2 dsy = dFdy(st);
	vec3 N = normalize(vec3(w_nrm.x, 0.0, w_nrm.z));
	vec3 Th = vec3(-N.z, 0.0, N.x);
	// ukuran kaca (m) = perubahan posisi / perubahan (s, t); di bidang datar rasionya konstan.
	// Dibulatkan ke 1 cm (ukuran kaca di build script kelipatan 1 cm) agar pusat jendela & hash stabil.
	float ws = abs(dsx.x) > abs(dsy.x) ? dot(dpx, Th) / dsx.x : dot(dpy, Th) / (abs(dsy.x) > 1e-7 ? dsy.x : 1e-7);
	float hs = abs(dsx.y) > abs(dsy.y) ? dpx.y / dsx.y : dpy.y / (abs(dsy.y) > 1e-7 ? dsy.y : 1e-7);
	vec3 Ts = Th * sign(ws);
	float W = clamp(round(abs(ws) * 100.0) * 0.01, 0.2, 6.0);
	float H = clamp(round(abs(hs) * 100.0) * 0.01, 0.2, 4.0);

	bool ortho = PROJECTION_MATRIX[3][3] > 0.5;
	vec3 rd_w = ortho ? -INV_VIEW_MATRIX[2].xyz : normalize(w_pos - INV_VIEW_MATRIX[3].xyz);
	vec3 ro = vec3(st.x * W, w_pos.y, 0.0);
	vec3 rd = vec3(dot(rd_w, Ts), rd_w.y, -dot(rd_w, N));
	float y0 = w_pos.y - st.y * H;
	vec3 center = w_pos - Ts * ((st.x - 0.5) * W) - vec3(0.0, (st.y - 0.5) * H, 0.0);
	// grid hash digeser offset tak-bulat: koordinat bangunan sering tepat kelipatan 0.125 m / 7 m
	float seed = hash13(floor(center * 4.0 + 0.2713) + 0.37);
	float house = hash13(vec3(floor((center.x + 0.0137) / 7.0), 1.0, floor((center.z + 0.0291) / 7.0)) + 11.7);
	vec3 room = window_interior(ro, rd, W, H, y0, seed, house);

	// gorden tersibak (8 cm di balik kaca) + poni, lalu vitrase tipis (3.5 cm). Etalase lebar: tanpa gorden.
	float rz = max(rd.z, 0.02);
	if (fract(house * 53.1) > 0.12 && W < 1.8) {
		vec2 c = ro.xy + rd.xy * (0.08 / rz);
		float cl = min(W * mix(0.12, 0.32, fract(seed * 23.3)), 0.45);
		float cr = min(W * mix(0.12, 0.32, fract(seed * 41.7)), 0.45);
		bool valance = fract(house * 97.3) > 0.5 && c.y > y0 + H - 0.16;
		if (c.x < cl || c.x > W - cr || valance) {
			// lipatan tak beraturan: dua gelombang, lekuk gelap, tepi dalam tergulung lebih gelap
			float ph = c.x / 0.075 * 6.2832;
			float pleat = 0.5 + 0.35 * sin(ph + 0.6 * sin(c.y * 2.1)) + 0.15 * sin(ph * 2.3 + 1.7);
			float shade = mix(0.42, 1.0, smoothstep(0.05, 0.95, pleat));
			float inner = valance ? 1.0 : mix(0.7, 1.0, smoothstep(0.0, 0.08, min(abs(c.x - cl), abs(c.x - W + cr))));
			float weave = 0.94 + 0.06 * textureLod(detail_noise, c * vec2(3.0, 1.2), 0.0).r;
			room = curtain_color(fract(house * 5.3)) * shade * inner * weave * interior_light * 1.4;
		}
	}
	if (fract(house * 29.9) > 0.55 && W < 1.8) {
		vec2 v = ro.xy + rd.xy * (0.035 / rz);
		float pl = 0.5 + 0.5 * sin(v.x / 0.035 * 6.2832);
		room = mix(room, vec3(0.85, 0.85, 0.82) * interior_light * 1.3, 0.18 + 0.2 * pl);
	}
	float edge = min(min(st.x, 1.0 - st.x) * W, min(st.y, 1.0 - st.y) * H);
	room *= mix(0.5, 1.0, smoothstep(0.0, 0.12, edge));  // bayangan kusen di tepi bukaan

	float fres = 0.04 + 0.96 * pow(1.0 - clamp(dot(N, -rd_w), 0.0, 1.0), 5.0);
	float dirt = texture(detail_noise, st * vec2(W, H) * 0.35 + seed).r;
	ALBEDO = vec3(0.015);
	ROUGHNESS = mix(0.02, 0.2, smoothstep(0.45, 0.8, dirt) * glass_dirt);
	METALLIC = 0.0;
	SPECULAR = 1.0;  // F0 0.08: kaca jendela (dua permukaan) memantul lebih kuat dari F0 kaca tunggal
	EMISSION = room * (1.0 - fres);
}
