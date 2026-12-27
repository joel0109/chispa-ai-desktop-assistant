// Cabeza: pelo pintado con ojos, rubor y boca dibujados por distancia sobre el frente. Unidades de la pieza.
VARYING vec3 vL;
VARYING vec3 vN;
VARYING vec4 vC;
VARYING vec2 vU;

float seg(vec2 p, vec2 a, vec2 b) {
    vec2 q = p - a, s = b - a;
    return length(q - s * clamp(dot(q, s) / dot(s, s), 0.0, 1.0));
}

float elipse(vec2 p, vec2 r) {
    float k = length(p / r);
    return (k - 1.0) * min(r.x, r.y);
}

vec3 ramp(float h) {
    vec3 c = mix(brasa1, brasa2, smoothstep(0.30, 0.68, h));
    return mix(c, brasa3, smoothstep(0.66, 1.0, h));
}

// Luz pintada: tres tonos suaves, brillo de metal, filo cálido y brasa por vértice.
vec3 pinta(vec3 col, float calor, float oc, float metal, vec3 N) {
    float a = dot(N, normalize(vec3(-0.42, 0.72, 0.62)));
    float tono = 0.55 * smoothstep(-0.30, 0.22, a) + 0.45 * smoothstep(0.20, 0.85, a);
    vec3 sombra = col * vec3(0.70, 0.61, 0.57);
    vec3 c = mix(sombra, col * 1.05, tono);
    c *= mix(vec3(0.72, 0.63, 0.57), vec3(1.0), smoothstep(0.10, 0.92, oc));
    float br = pow(max(dot(N, normalize(vec3(-0.25, 0.42, 0.90))), 0.0), 26.0);
    float br2 = smoothstep(0.55, 0.75, dot(N, normalize(vec3(0.75, 0.35, 0.35))));
    c += (vec3(1.0, 0.95, 0.86) * br * 0.75 + col * br2 * 0.35) * metal;
    float filo = smoothstep(0.62, 0.95, 1.0 - max(N.z, 0.0));
    c += brasa2 * filo * 0.10 * (0.4 + max(-N.y, 0.0));
    float h = calor * (0.90 + 0.12 * pulso);
    c = mix(c, ramp(h), smoothstep(0.05, 0.50, h));
    return c;
}

float tapa(float d) { float aa = fwidth(d) * 0.75; return smoothstep(aa, -aa, d); }

void ojo(inout vec3 c, vec2 p, float lado, float abre) {
    p.x *= lado;                                             // +x hacia afuera de la cara
    float a = clamp(abre, 0.0, 1.25) * (1.0 - feliz);
    vec2 R = vec2(8.45, 9.4 * max(1.0, abre));
    // párpado de arriba; con pena cae hacia afuera, con enojo hacia adentro
    float parp = mix(-R.y * 0.75, R.y * 0.88, clamp(a, 0.0, 1.0)) + 0.10 * p.x - pena * (0.32 * p.x + 2.2) + enojo * (0.30 * p.x - 2.0);
    float dentro = max(elipse(p, R), p.y - parp);
    float ver = smoothstep(0.12, 0.30, a);
    c = mix(c, vec3(0.17, 0.075, 0.05), tapa(dentro - 0.7) * ver);
    float superior = max(abs(p.y - parp) - 0.9, elipse(p, R + vec2(0.55)));
    float punta = seg(p, vec2(R.x * 0.72, parp - 0.4), vec2(R.x + 0.7, parp + 0.7)) - 0.4;
    c = mix(c, vec3(0.22, 0.10, 0.065), tapa(min(superior, punta)) * ver);
    vec2 q = p - vec2(mira.x * 2.6 * lado, mira.y * 2.4);
    float ri = length(q / vec2(1.0, 1.12));
    vec3 iris = mix(iris1, iris2, smoothstep(5.0, -8.5, q.y));
    iris = mix(iris, iris3, smoothstep(6.0, 8.1, ri) * smoothstep(2.0, -7.0, q.y));
    iris = mix(iris, iris4, smoothstep(8.0, 8.7, ri));
    iris = mix(iris, vec3(0.10, 0.035, 0.03), tapa(ri - 4.35 - 0.3 * pena));
    vec2 b = vec2(p.x * lado, p.y);
    iris = mix(iris, vec3(1.0, 0.98, 0.92), tapa(length(b - vec2(-2.5, 3.6)) - 1.7));
    iris = mix(iris, vec3(1.0, 0.90, 0.72), tapa(length(b - vec2(2.8, -3.7)) - 0.8) * 0.9);
    iris *= mix(0.62, 1.0, smoothstep(0.0, 4.5, parp - p.y));     // sombra del párpado
    c = mix(c, iris, tapa(dentro) * ver);
    c = mix(c, vec3(0.22, 0.10, 0.065), tapa(superior) * ver);
    // ojo cerrado: arco hacia abajo al dormir, hacia arriba (^) al estar feliz
    float k = mix(-1.0, 1.0, feliz);
    float y = p.y + 1.5 - k * (3.6 - 0.075 * p.x * p.x);
    float arco = max(abs(y) / sqrt(1.0 + 0.0225 * p.x * p.x) - 0.95, abs(p.x) - 7.8);
    c = mix(c, vec3(0.20, 0.09, 0.06), tapa(arco) * (1.0 - ver));
}

void MAIN() {
    vec3 N = normalize(vN);
    vec3 col = vC.rgb;
    float frente = smoothstep(6.0, 14.0, vL.z);
    vec2 p = vL.xy - vec2(0.0, 38.0);
    // la cara lleva menos sombra de mechones para que se lea a tamaño de escritorio
    float claro = frente * smoothstep(1.15, 0.75, length(p / vec2(43.0, 31.0)));
    float rub = exp(-dot((vec2(abs(p.x), p.y) - vec2(32.0, -6.5)) / vec2(8.5, 5.5), (vec2(abs(p.x), p.y) - vec2(32.0, -6.5)) / vec2(8.5, 5.5)));
    col = mix(col, vec3(0.98, 0.50, 0.40), rub * frente * (0.34 + 0.46 * rubor));
    col = mix(col, zona, claro * 0.3);
    float moflete = smoothstep(1.15, 0.65, length((vec2(abs(vL.x), vL.y) - vec2(10.0, 29.0)) / vec2(12.5, 8.5))) * frente;
    col = mix(col, hocico, moflete * 0.96);
    vec3 c = pinta(col, vC.a, mix(vU.x, 1.0, claro * 0.6), 0.0, N);
    vec2 sim = vec2(abs(vL.x), vL.y);
    float bajoHocico = exp(-dot((sim - vec2(10.0, 19.5)) / vec2(14.5, 3.5), (sim - vec2(10.0, 19.5)) / vec2(14.5, 3.5)));
    float bajoPomulo = exp(-dot((sim - vec2(33.0, 23.0)) / vec2(9.0, 5.0), (sim - vec2(33.0, 23.0)) / vec2(9.0, 5.0)));
    float bajoCeja = exp(-dot((sim - vec2(21.0, 57.0)) / vec2(12.0, 2.5), (sim - vec2(21.0, 57.0)) / vec2(12.0, 2.5)));
    c *= 1.0 - frente * (0.13 * bajoHocico + 0.08 * bajoPomulo + 0.10 * bajoCeja);
    if (frente > 0.5) {
        ojo(c, p - vec2(-21.0, 9.0), -1.0, abreIzq);
        ojo(c, p - vec2(21.0, 9.0), 1.0, abreDer);
        // Dos mofletes claros; el trazo sigue cada uno y se abre sin estirarlos.
        vec2 q = vL.xy - vec2(0.0, 27.0);
        float ax = abs(q.x);
        float an = mix(mix(11.0, 19.0, smoothstep(-0.5, 0.8, sonrisa)), 14.8, smoothstep(0.0, 0.4, boca));
        float u = clamp(ax / an, 0.0, 1.0);
        float curva = smoothstep(-0.3, 0.45, sonrisa);
        float lab = 1.0 - 5.0 * curva * sin(u * 3.14159) + 2.0 * sonrisa * u * u;
        lab = mix(lab, 1.5 - 7.0 * u * u, pena);
        float arriba = mix(lab, 1.0 + 0.5 * u * u, smoothstep(0.02, 0.4, boca));
        float abajo = min(arriba - 0.3 * boca, 1.0 - 15.0 * boca * sqrt(max(1.0 - u * u, 0.0)) + 2.0 * sonrisa * u * u);
        float hueco = max(max(q.y - arriba, abajo - q.y), ax - an);
        hueco = boca > 0.04 ? hueco : 100.0;
        vec3 interior = vec3(0.24, 0.055, 0.045);
        float lengua = tapa(elipse(q - vec2(0.0, 1.0 - 14.5 * boca), vec2(8.0, 5.5 * boca + 0.3)));
        interior = mix(interior, vec3(0.88, 0.38, 0.39), lengua);
        c = mix(c, vec3(0.24, 0.10, 0.07), tapa(hueco - 0.85));
        c = mix(c, interior, tapa(hueco));
        float linea = max(abs(q.y - arriba) - 0.9, ax - an);
        linea = min(linea, seg(q, vec2(0.0, 1.0), vec2(0.0, 5.2)) - 0.8);
        c = mix(c, vec3(0.27, 0.12, 0.08), tapa(linea));
    }
    FRAGCOLOR = vec4(c, 1.0);
}
