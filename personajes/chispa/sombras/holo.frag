// Mini holograma que revisa en la mano: marco, barras y una línea que recorre.
VARYING vec2 pos;

void MAIN() {
    vec2 p = pos;
    vec2 b = abs(p - 0.5);
    float borde = max(b.x, b.y);
    float aa = fwidth(p.x) * 1.2;
    float marco = smoothstep(aa, -aa, abs(borde - 0.47) - 0.012) * step(0.30, min(b.x, b.y) + 0.12);
    float i = floor(p.x * 6.0);
    float alto = 0.22 + 0.42 * (0.5 + 0.5 * sin(i * 2.3 + tiempo * 1.7));
    float barra = step(0.2, fract(p.x * 6.0)) * step(fract(p.x * 6.0), 0.8) * step(0.13, p.y) * step(p.y, alto) * step(0.10, p.x) * step(p.x, 0.90);
    float raya = exp(-abs(p.y - fract(tiempo * 0.5)) * 34.0) * step(borde, 0.46);
    float alfa = clamp(marco * 0.9 + barra * 0.75 + raya * 0.5 + 0.10 * step(borde, 0.47), 0.0, 1.0) * fuerza;
    FRAGCOLOR = vec4(luz.rgb * alfa, alfa);
}
