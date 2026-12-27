#version 440
// Aro de Fuego: anillo, haz, sub-arco y chispas en una sola pasada. Medidas en pixeles logicos desde el centro.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 sale;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float t;          // segundos
    float abre;       // 0 cerrado, 1 abierto
    float cerca;
    float lejos;
    float haz;        // 0..1
    float hazAng;
    float sub;        // 0..1
    float subAng;
    float subAncho;   // semiancho en radianes
    float haz2;
    float golpe;      // destello al confirmar
    vec2 tam;
    vec2 hija;        // centro de la runa hija apuntada
    vec4 claro;
    vec4 vivo;
};
const float PI = 3.14159265;

float azar(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float ruido(vec3 p) {
    vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(mix(azar(i), azar(i + vec3(1,0,0)), f.x), mix(azar(i + vec3(0,1,0)), azar(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(azar(i + vec3(0,0,1)), azar(i + vec3(1,0,1)), f.x), mix(azar(i + vec3(0,1,1)), azar(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { return ruido(p) * .57 + ruido(p * 2.07 + 7.) * .29 + ruido(p * 4.3 + 19.) * .14; }
float dif(float a, float b) { return mod(a - b + PI, 2. * PI) - PI; }

// Lenguas sobre un arco de radio r0. Devuelve calor 0..1.5
float arco(float r, float a, float r0, float alto) {
    float d = r - r0;
    if (d < -26. || d > alto * 1.6) return 0.;
    float b = a - max(d, 0.) * .0075;                    // las lenguas se tumban al girar
    vec2 u = vec2(cos(b), sin(b)) * r0 * .034;
    float n = fbm(vec3(u, d * .030 - t * 1.15));
    float lengua = pow(n, 1.7) * alto * 2.0;
    float fuera = d > 0. ? smoothstep(lengua, lengua * .15, d) * (.30 + .75 * n) : smoothstep(-13., 0., d) * .8;
    float nucleo = exp(-abs(d + 2. * (n - .5)) * .42) * (.75 + .5 * n);
    float halo = exp(-abs(d) * .085) * .20;
    return fuera * .85 + nucleo + halo;
}
// Llama en flecha de A a B
float flecha(vec2 p, vec2 A, vec2 B, float grueso) {
    vec2 e = B - A; float L = length(e); if (L < 1.) return 0.;
    e /= L; vec2 q = p - A; float x = dot(q, e) / L, y = dot(q, vec2(-e.y, e.x));
    if (x < -.05 || x > 1.12 || abs(y) > grueso * 3.) return 0.;
    float n = fbm(vec3(x * L * .035 - t * 4.2, y * .10, t * .8));
    float w = grueso * (.08 + .92 * smoothstep(0., .78, x)) * smoothstep(1.08, .74, x);
    return smoothstep(w * (.6 + n), 0., abs(y)) * smoothstep(-.02, .25, x) * (.6 + .8 * n)
         + exp(-abs(y) / (grueso * .55)) * .18 * smoothstep(0., .5, x) * smoothstep(1.1, .8, x);
}
// Signo runico: tres trazos al azar en una celda de 3x3
float runa(vec2 q, float s) {
    float d = 9.;
    for (int i = 0; i < 3; i++) {
        float k = s * 7. + float(i) * 3.;
        vec2 a = vec2(floor(azar(vec3(k, 1., 2.)) * 3.) - 1., float(i) - 1.), b = vec2(floor(azar(vec3(k, 5., 9.)) * 3.) - 1., 1. - float(i) * .9);
        a.x *= .7; b.x *= .7;
        vec2 pa = q - a, ba = b - a; float h = clamp(dot(pa, ba) / max(dot(ba, ba), .01), 0., 1.);
        d = min(d, length(pa - ba * h));
    }
    return smoothstep(.24, .08, d);
}

void main() {
    vec2 p = (qt_TexCoord0 - .5) * tam;
    float r = length(p), a = atan(p.y, p.x);
    float vista = smoothstep(0., .5, abre);
    // El fuego prende arriba y corre por los dos lados
    float prende = smoothstep(abre * 1.18, abre * 1.18 - .16, abs(dif(a, -PI / 2.)) / PI);

    float oscuro = smoothstep(cerca + 78., cerca - 8., r) * .66 * vista;
    float ds = abs(dif(a, subAng)) - subAncho;
    float cinta = smoothstep(.16, -.02, ds);
    oscuro = max(oscuro, sub * cinta * smoothstep(lejos + 74., lejos + 10., r) * smoothstep(cerca - 10., cerca + 40., r) * .55);
    vec4 c = vec4(vec3(.043, .078, .118) * oscuro, oscuro);

    float calor = 0.;
    if (r < cerca + 74. && r > cerca - 30.) {
        float foco = haz * exp(-pow(dif(a, hazAng) * 3.2, 2.));
        calor += arco(r, a, cerca, 27. + 16. * foco + 22. * golpe) * prende * (1. + .35 * foco + golpe * .5);
        // doble anillo interior con signos
        float l = smoothstep(1.3, .3, abs(r - (cerca - 13.))) + smoothstep(1.1, .2, abs(r - (cerca - 31.))) * .8;
        float n = 40., g = (a / (2. * PI) + .5) * n + t * .05, i = floor(g);
        vec2 q = vec2((fract(g) - .5) * 2. * PI * (cerca - 22.) / n, (cerca - 22.) - r) / 5.2;
        float s = runa(q, mod(i, n)) * step(.28, azar(vec3(mod(i, n), 3., 3.)));
        float m = (l * .55 + s * .75) * prende;
        vec3 oro = mix(vec3(.79, .55, .26), claro.rgb, .35 + .5 * foco);
        c = vec4(mix(c.rgb, oro, m), max(c.a, m));
    }
    if (sub > .01 && r > lejos - 30. && r < lejos + 46.)
        calor += arco(r, a, lejos, 15.) * sub * smoothstep(.13, -.03, ds) * .85;
    vec2 e = vec2(cos(hazAng), sin(hazAng));
    if (haz > .01) calor += flecha(p, e * 46., e * mix(60., cerca - 26., haz), 15.) * haz * 1.25;
    if (haz2 > .01) calor += flecha(p, e * (cerca + 30.), mix(e * (cerca + 34.), hija * (1. - 24. / lejos), haz2), 9.) * haz2 * 1.2;

    // Chispas que suben y giran
    if (r > cerca && r < cerca + 72.) {
        for (int k = 0; k < 2; k++) {
            float n = 34. + float(k) * 13., g = (a / (2. * PI) + .5) * n + t * (.22 + .1 * float(k)), i = mod(floor(g), n);
            float h = azar(vec3(i, float(k), 1.)), v = fract(t * (.35 + .5 * h) + h * 7.);
            vec2 q = vec2((fract(g) - .3 - .4 * h) * 2. * PI * r / n, r - cerca - 6. - v * 58.);
            calor += smoothstep(2.1 * (1. - v * .6), .3, length(q * vec2(1., .7))) * (1. - v) * 1.3 * prende * step(.45, h);
        }
    }
    vec3 f = mix(vivo.rgb * .75, vivo.rgb, smoothstep(.0, .35, calor));
    f = mix(f, claro.rgb, smoothstep(.35, .95, calor));
    f = mix(f, vec3(1., .96, .82), smoothstep(1.05, 1.9, calor));
    float al = clamp(calor * 1.15, 0., 1.);
    c = vec4(c.rgb * (1. - al) + f * al, c.a + al * (1. - c.a));
    sale = c * qt_Opacity * smoothstep(0., .12, abre);
}
