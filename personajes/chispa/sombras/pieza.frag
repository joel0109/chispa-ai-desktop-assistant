// Pieza pintada, con la «J» opcional: runa.xy = centro, runa.z = tamaño, runa.w = 0 sin runa, 1 rúnica, 2 con remates.
VARYING vec3 vL;
VARYING vec3 vN;
VARYING vec4 vC;
VARYING vec2 vU;

float seg(vec2 p, vec2 a, vec2 b) {
    vec2 q = p - a, s = b - a;
    return length(q - s * clamp(dot(q, s) / dot(s, s), 0.0, 1.0));
}

vec3 ramp(float h) {
    vec3 c = mix(brasa1, brasa2, smoothstep(0.30, 0.68, h));
    return mix(c, brasa3, smoothstep(0.66, 1.0, h));
}

// Luz pintada: tres tonos suaves, brillo de metal, filo cálido y brasa por vértice.
vec3 pinta(vec3 col, float calor, float oc, float metal, vec3 N) {
    float a = dot(N, normalize(vec3(-0.42, 0.72, 0.62)));
    float tono = 0.55 * smoothstep(-0.30, 0.22, a) + 0.45 * smoothstep(0.20, 0.85, a);
    vec3 sombra = col * vec3(0.56, 0.47, 0.50);
    vec3 c = mix(sombra, col * 1.05, tono);
    c *= mix(vec3(0.50, 0.38, 0.36), vec3(1.0), smoothstep(0.10, 0.92, oc));
    float br = pow(max(dot(N, normalize(vec3(-0.25, 0.42, 0.90))), 0.0), 26.0);
    float br2 = smoothstep(0.55, 0.75, dot(N, normalize(vec3(0.75, 0.35, 0.35))));
    c += (vec3(1.0, 0.95, 0.86) * br * 0.75 + col * br2 * 0.35) * metal;
    float filo = smoothstep(0.62, 0.95, 1.0 - max(N.z, 0.0));
    c += brasa2 * filo * 0.10 * (0.4 + max(-N.y, 0.0));
    float h = calor * (0.90 + 0.12 * pulso);
    c = mix(c, ramp(h), smoothstep(0.05, 0.50, h));
    return c;
}

void MAIN() {
    vec3 N = normalize(vN);
    vec3 c = pinta(vC.rgb, clamp(vC.a + calorExtra * vC.a, 0.0, 1.0), vU.x, vU.y, N);
    if (runa.w > 0.5) {
        vec2 p = (vL.xy - runa.xy) / runa.z;
        float d;
        if (runa.w < 1.5) {
            d = seg(p, vec2(0.16, 0.62), vec2(0.06, -0.15));
            d = min(d, seg(p, vec2(0.06, -0.15), vec2(-0.12, -0.55)));
            d = min(d, seg(p, vec2(-0.12, -0.55), vec2(-0.55, -0.48)));
            d = min(d, seg(p, vec2(-0.12, 0.42), vec2(0.50, 0.50)));
            d -= 0.115;
        } else {
            d = seg(p, vec2(0.10, 0.55), vec2(0.10, -0.25)) - 0.17;
            d = min(d, seg(p, vec2(-0.28, 0.60), vec2(0.48, 0.60)) - 0.10);
            d = min(d, seg(p, vec2(0.10, -0.25), vec2(-0.10, -0.55)) - 0.15);
            d = min(d, seg(p, vec2(-0.10, -0.55), vec2(-0.45, -0.40)) - 0.13);
        }
        float aa = fwidth(d) * 0.8;
        float frente = step(0.0, vL.z);
        float letra = smoothstep(aa, -aa, d) * frente;
        float halo = exp(-max(d, 0.0) * 5.0) * 0.55 * frente * (0.6 + 0.4 * pulso);
        c = mix(c, brasa2, halo * energia);
        c = mix(c, mix(brasa2, brasa3, 0.55 + 0.45 * pulso), letra * (0.35 + 0.65 * energia));
    }
    FRAGCOLOR = vec4(c, 1.0);
}
