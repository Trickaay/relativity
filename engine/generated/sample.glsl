#version 450



layout(binding = 0) uniform UBO {
    int width;
    int height;
} ubo;

vec3 tint(vec3 n, vec3 light, vec3 base, vec3 haze) {
    float day = max(dot(n, light), 0.0);
    float rim = pow(max((1.0 - n.z), 0.0), 2.1);
    return ((base * (0.041 + (0.959 * pow(day, 0.72)))) + ((haze * rim) * (0.18 + (0.82 * day))));
}

vec3 belts(float lat, vec3 high, vec3 low, float turbulence) {
    float t = (lat + (0.023 * turbulence));
    float wave = ((((0.51 + (0.2 * sin((t * 31.0)))) + (0.16 * cos((t * 55.0)))) + (0.1 * sin((t * 129.0)))) + (0.05 * cos((t * 330.0))));
    return ((high * wave) + (low * (1.0 - wave)));
}

float relative_flux(float range_au, float visible) {
    return (visible / max((range_au * range_au), 1e-06));
}

float air_density(float altitude, float scale_height) {
    return pow(0.36787944117, (max(altitude, 0.0) / scale_height));
}

layout(location = 0) out vec4 FragColor;

void main() {
    vec2 frag_coord = gl_FragCoord.xy;
    vec3 out_color = vec3(0.0);
    vec3 uv = vec3((frag_coord.x / float(ubo.width)), (frag_coord.y / float(ubo.height)), 1.0);
    vec3 n = normalize(uv);
    vec3 base = belts(n.y, vec3(0.98, 0.83, 0.65), vec3(0.64, 0.41, 0.25), n.x);
    float flux = relative_flux(1.0, 1.0);
    float density = air_density(0.0, 1.0);
    out_color = tint(n, vec3(0.0, 0.0, 1.0), (base * flux), (vec3(0.3, 0.7, 0.9) * density));
    FragColor = vec4(out_color, 1.0);
}