// Trazo de tinta: la misma pieza un poco más gruesa, vista por dentro.
VARYING vec4 vC;

void MAIN() {
    vC = COLOR;
    POSITION = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX + NORMAL * grosor, 1.0);
}
