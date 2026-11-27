// Daun vegetasi (M_Foliage): kartu foto ber-alpha dari atlas Texture2DArray
// (tools/blender/build_foliage_textures.py), dua sisi, tembus cahaya, bergoyang angin.
// Atribut mesh (tools/blender/bemok/foliage.py): UV = kotak varian di atlas, UV2.x = layer + 0.5 * ao,
// UV2.y = bobot angin, normal = normal tajuk (sama untuk kedua sisi kartu).
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

#include "res://assets/shaders/wind.gdshaderinc"

uniform sampler2DArray foliage_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D tint_noise : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float alpha_cut : hint_range(0.0, 1.0) = 0.5;
uniform float mip_alpha_boost : hint_range(0.0, 1.0) = 0.3;  // jaga kerapatan daun saat mipmap (jauh)
uniform float translucency : hint_range(0.0, 1.0) = 0.55;
uniform float tint_scale = 0.012;  // variasi warna antar pohon (1/m)

varying flat float v_layer;
varying float v_ao;
varying vec3 v_wpos;

void vertex() {
	v_layer = floor(UV2.x + 0.25);
	v_ao = clamp((UV2.x - v_layer) * 2.0, 0.0, 1.0);
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX += (vec4(wind_offset(wp, UV2.y, TIME), 0.0) * MODEL_MATRIX).xyz;  // dunia -> lokal (tanpa skala)
	v_wpos = wp;
}

void fragment() {
	vec4 tex = texture(foliage_albedo, vec3(UV, v_layer));
	// mipmap merata-ratakan alpha -> daun menipis di kejauhan; naikkan alpha sesuai level mip
	vec2 size = vec2(textureSize(foliage_albedo, 0).xy);
	vec2 dx = dFdx(UV * size);
	vec2 dy = dFdy(UV * size);
	float lod = max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy))));
	ALPHA = tex.a * (1.0 + lod * mip_alpha_boost);
	ALPHA_SCISSOR_THRESHOLD = alpha_cut;

	float n = texture(tint_noise, v_wpos.xz * tint_scale).r;
	vec3 alb = tex.rgb * mix(vec3(0.86, 0.92, 0.8), vec3(1.1, 1.06, 0.92), n) * mix(0.35, 1.0, v_ao);
	ALBEDO = alb;
	ROUGHNESS = 0.6;
	SPECULAR = 0.35;
	BACKLIGHT = alb * translucency;
	AO = mix(0.45, 1.0, v_ao);
	AO_LIGHT_AFFECT = 0.35;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;  // Godot membalik normal sisi belakang; normal tajuk harus tetap ke luar
	}
}
