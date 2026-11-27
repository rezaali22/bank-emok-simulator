// Batang & dahan vegetasi (M_Bark): kulit kayu foto PBR (layer bark/palm di surf_albedo, Poly Haven CC0)
// dengan UV silinder dari tools/blender/bemok/foliage.py. UV2.x = kode + 0.5 * ao, UV2.y = bobot angin.
// Kode: 0 kulit kayu pohon, 1 batang kelapa, 2 batang semu pisang, 3 buah kelapa (BARK_CODE).
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://assets/shaders/surface_layers.gdshaderinc"
#include "res://assets/shaders/wind.gdshaderinc"

uniform sampler2DArray surf_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray surf_normal : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;

varying flat float v_code;
varying float v_ao;

void vertex() {
	v_code = floor(UV2.x + 0.25);
	v_ao = clamp((UV2.x - v_code) * 2.0, 0.0, 1.0);
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX += (vec4(wind_offset(wp, UV2.y, TIME), 0.0) * MODEL_MATRIX).xyz;
}

float luma(vec3 c) {
	return dot(c, vec3(0.2126, 0.7152, 0.0722));
}

void fragment() {
	int code = int(v_code + 0.5);
	int layer = (code == 1 || code == 3) ? SURF_PALM : SURF_BARK;
	vec4 a = texture(surf_albedo, vec3(UV, float(layer)));
	vec4 nm = texture(surf_normal, vec3(UV, float(layer)));
	vec3 alb = a.rgb;
	float rough = a.a;
	if (code == 2) {         // batang semu pisang: hijau kekuningan, serat dari tekstur kulit kayu
		alb = vec3(0.30, 0.40, 0.13) * (luma(a.rgb) / SURF_LUMA[SURF_BARK]);
		rough = 0.55;
	} else if (code == 3) {  // buah kelapa muda
		alb = vec3(0.32, 0.36, 0.08) * (0.6 + 0.4 * luma(a.rgb) / SURF_LUMA[SURF_PALM]);
		rough = 0.45;
	}
	ALBEDO = alb * mix(0.5, 1.0, v_ao);
	ROUGHNESS = rough;
	NORMAL_MAP = vec3(nm.rg, 1.0);
	NORMAL_MAP_DEPTH = normal_strength;
	AO = nm.b;
	AO_LIGHT_AFFECT = 0.3;
}
