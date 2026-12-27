// Aro holográfico: arcos, marcas y avance del cronómetro. Plano sin luz, con alfa.
VARYING vec2 pos;

void MAIN() {
    vec2 p = pos * 2.0 - 1.0;
    float r = length(p);
    float a = atan(p.x, p.y) / 6.2831853;
    float aa = fwidth(r);
    float fino = smoothstep(aa, -aa, abs(r - 0.93) - 0.004) * 0.55;
    float g1 = fract(a * 3.0 + giro);
    float arcos = smoothstep(aa, -aa, abs(r - 0.85) - 0.020) * smoothstep(0.0, 0.02, g1) * smoothstep(0.62, 0.60, g1);
    float g2 = fract(a * 72.0 - giro * 9.0);
    float marcas = smoothstep(aa, -aa, abs(r - 0.755) - 0.022) * smoothstep(0.30, 0.22, abs(g2 - 0.5)) * 0.42;
    float niebla = exp(-abs(r - 0.86) * 15.0) * 0.20;
    float v = fract(a + 1.0);
    float cron = avance < 0.0 ? 0.0 : smoothstep(aa, -aa, abs(r - 0.93) - 0.030) * mix(0.16, 1.0, step(v, avance));
    float alfa = clamp((fino + arcos * 0.85 + marcas + niebla) * fuerza + cron, 0.0, 1.0) * smoothstep(1.0, 0.97, r);
    vec3 c = mix(luz.rgb, vec3(1.0), 0.25 * arcos);
    FRAGCOLOR = vec4(c * alfa, alfa);
}
