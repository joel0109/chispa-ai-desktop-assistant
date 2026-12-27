// Llama dibujada: lengua principal con dos laterales, tres tonos y ondulación hacia arriba.
VARYING vec2 pos;

float az(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float ru(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(az(i), az(i + vec2(1.0, 0.0)), f.x), mix(az(i + vec2(0.0, 1.0)), az(i + vec2(1.0, 1.0)), f.x), f.y);
}
float lengua(vec2 p, float x0, float alto, float ancho, float fase) {
    float y = clamp(p.y / alto, 0.0, 1.0);
    float x = p.x - x0 - (sin(p.y * 6.0 - tiempo * 5.0 + fase) * 0.10 + 0.05) * y;
    float w = ancho * pow(sin(3.14159 * pow(clamp(y * 0.93 + 0.07, 0.0, 1.0), 0.62)), 0.9);
    return w - abs(x) - step(alto, p.y) - step(p.y, 0.0);
}

void MAIN() {
    vec2 p = vec2(pos.x * 2.0 - 1.0, pos.y);
    p.x += (ru(vec2(p.x * 3.0, p.y * 4.0 - tiempo * 2.6)) - 0.5) * 0.34 * p.y;
    float m = 0.5 + 0.5 * sin(tiempo * 3.1);
    float d = lengua(p, 0.04, (0.76 + 0.06 * m) * fuerza, 0.40, 0.0);
    d = max(d, lengua(p, -0.40, (0.52 - 0.07 * m) * fuerza, 0.22, 1.7));
    d = max(d, lengua(p, 0.44, (0.46 + 0.07 * m) * fuerza, 0.21, 3.9));
    float aa = min(fwidth(d), 0.05);
    float a = smoothstep(-aa, aa, d);
    vec3 c = mix(brasa1 * 1.1, brasa2, smoothstep(0.02, 0.10, d));
    c = mix(c, mix(brasa2, brasa3, 0.75), smoothstep(0.12, 0.17, d - p.y * 0.10));
    c = mix(c, vec3(1.0, 0.98, 0.82), smoothstep(0.24, 0.31, d - p.y * 0.16));
    float pie = smoothstep(0.0, 0.22, pos.y);
    float halo = exp(-dot(vec2(p.x, (pos.y - 0.34) * 1.7), vec2(p.x, (pos.y - 0.34) * 1.7)) * 4.5) * 0.30 * fuerza;
    halo *= smoothstep(1.0, 0.7, abs(pos.x * 2.0 - 1.0)) * smoothstep(0.0, 0.2, pos.y) * smoothstep(1.0, 0.75, pos.y);
    a *= pie * smoothstep(1.0, 0.95, pos.y);
    FRAGCOLOR = vec4(mix(brasa2 * halo, c, a), max(a, halo));
}
