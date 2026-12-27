// Un solo plano para todos los efectos de luz sueltos: brasas, golpe, ondas, cono, nube, vapor y estrellas.
VARYING vec2 pos;

float az(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
vec4 pon(vec4 a, vec3 c, float f) { f = clamp(f, 0.0, 1.0); return vec4(a.rgb * (1.0 - f) + c * f, a.a + f * (1.0 - a.a)); }
float disco(vec2 p, float r) { float d = length(p) - r; float aa = 0.8; return smoothstep(aa, -aa, d); }

void MAIN() {
    vec2 p = (pos - 0.5) * 300.0;
    vec4 s = vec4(0.0);
    vec3 cian = vec3(0.45, 0.90, 1.0);
    // resplandor bajo la roca
    vec2 g = (p - vec2(0.0, -134.0)) / vec2(50.0, 10.0);
    s = pon(s, brasa2, exp(-dot(g, g) * 1.5) * 0.42 * energia);
    // brasas que suben
    for (int i = 0; i < 9; i++) {
        float n = float(i), v = fract(tiempo * (0.10 + 0.05 * az(n)) + az(n + 7.0));
        float x = (az(n + floor(tiempo * (0.10 + 0.05 * az(n)) + az(n + 7.0)) * 3.7) - 0.5) * 170.0;
        vec2 q = p - vec2(x + sin(v * 9.0 + n) * 5.0, -112.0 + v * 150.0);
        s = pon(s, mix(brasa2, brasa3, az(n + 3.0)), disco(q, 1.7 * (1.0 - v)) * energia * sin(v * 3.14159));
    }
    // golpe: abanico de chispas desde el punto de impacto
    if (golpe > 0.0 && golpe < 1.0) {
        float o = 1.0 - (1.0 - golpe) * (1.0 - golpe);
        for (int i = 0; i < 18; i++) {
            float n = float(i), an = mix(0.12, 3.02, (n + az(n + semilla)) / 18.0);
            vec2 dir = vec2(cos(an), sin(an));
            vec2 q = p - impacto - dir * o * (34.0 + 46.0 * az(n * 3.1 + semilla)) + vec2(0.0, golpe * golpe * 26.0);
            float l = dot(q, dir), w = abs(dot(q, vec2(-dir.y, dir.x)));
            float raya = smoothstep(1.5, 0.4, w) * smoothstep(8.0 * (1.0 - golpe) + 1.0, 0.0, abs(l));
            s = pon(s, mix(brasa2, brasa3, 0.7), raya * (1.0 - golpe * golpe));
        }
        vec2 q = p - impacto;
        s = pon(s, brasa3, exp(-dot(q, q) * 0.006) * max(0.0, 1.0 - golpe * 3.2) * 0.9);
    }
    // ondas de escucha a los lados de la cabeza
    if (ondas > 0.01) {
        vec2 q = vec2(abs(p.x - foco.x), p.y - foco.y);
        float r = length(q), an = abs(atan(q.y, q.x));
        for (int i = 0; i < 3; i++) {
            float k = float(i);
            float on = smoothstep(1.6, 0.6, abs(r - 88.0 - k * 9.0)) * smoothstep(0.34, 0.26, an);
            s = pon(s, mix(brasa2, brasa3, 0.35), on * ondas * clamp(1.15 - k * 0.42 + nivel * 1.5 + 0.25 * sin(tiempo * 6.0 - k), 0.0, 1.0));
        }
    }
    // cono de escaneo
    if (cono > 0.01) {
        vec2 q = p - foco;
        float an = atan(q.y, q.x) - cono_ang, r = length(q);
        float f = smoothstep(0.36, 0.32, abs(an)) * smoothstep(20.0, 32.0, r) * smoothstep(135.0, 100.0, r);
        float raya = 0.5 + 0.5 * sin(r * 0.35 - tiempo * 9.0);
        s = pon(s, cian, f * cono * (0.20 + 0.20 * raya + 0.4 * exp(-abs(abs(an) - 0.33) * 60.0)));
    }
    // nube de pensamiento con un engranaje
    if (nube > 0.01) {
        vec2 c0 = vec2(112.0, 116.0 + 1.5 * sin(tiempo * 1.7));
        vec2 q = (p - c0) / max(nube, 0.05);
        float d = length(q) - 17.0;
        for (int i = 0; i < 8; i++) { float a = float(i) * 0.7854; d = min(d, length(q - vec2(cos(a) * 17.0, sin(a) * 12.0)) - 10.0); }
        d = min(d, length(p - vec2(84.0, 88.0)) - 4.2 * nube);
        d = min(d, length(p - vec2(76.0, 78.0)) - 2.4 * nube);
        float ll = smoothstep(0.8, -0.8, d);
        s = pon(s, vec3(0.13, 0.33, 0.42), ll * 0.82);
        s = pon(s, cian, smoothstep(1.7, 0.6, abs(d + 0.6)) * 0.95);
        float a = atan(q.y, q.x) + tiempo * 0.9, r = length(q);
        float eng = max(r - 10.5 - 2.6 * smoothstep(-0.25, 0.25, cos(a * 8.0)), 4.6 - r);
        s = pon(s, cian, smoothstep(0.7, -0.7, eng) * step(0.4, nube));
    }
    // vapor de la pena
    if (vapor > 0.01) {
        for (int i = 0; i < 5; i++) {
            float n = float(i), v = fract(tiempo * 0.32 + n * 0.2);
            vec2 q = p - vec2(foco.x + 6.0 * sin(v * 5.0 + n), foco.y + 50.0 + v * 46.0);
            s = pon(s, vec3(0.93, 0.94, 0.97), disco(q, 4.0 + 7.0 * v) * vapor * 0.72 * sin(v * 3.14159));
        }
    }
    // estrellas del éxito
    if (estrellas > 0.01) {
        for (int i = 0; i < 6; i++) {
            float n = float(i);
            vec2 q = p - vec2((mod(n, 2.0) * 2.0 - 1.0) * (92.0 + 26.0 * az(n + 1.0)), -20.0 + 48.0 * floor(n * 0.5) + 14.0 * az(n + 5.0));
            float t = (7.0 + 5.0 * az(n + 2.0)) * estrellas * (0.7 + 0.3 * sin(tiempo * 5.0 + n * 2.0));
            float e = sqrt(abs(q.x) / t) + sqrt(abs(q.y) / t);
            s = pon(s, mix(brasa3, vec3(1.0), 0.5), smoothstep(1.06, 0.92, e));
        }
    }
    float borde = smoothstep(150.0, 144.0, max(abs(p.x), abs(p.y)));
    FRAGCOLOR = s * borde;
}
