"""Resta el ruido estable (ventilador, aire) al audio del micrófono, a trozos y sin guardar nada."""
import numpy as np

N, H, HZ = 512, 128, 16000
FUERZA, PISO, GRAVE = 2.0, .08, 150


class Limpia:
    """El ruido de cada frecuencia es lo que hay casi siempre en los últimos 4 s; la voz va y viene y no cuenta."""
    def __init__(self):
        self.v = np.hanning(N + 1)[:N]
        self.ent, self.sal = np.zeros(N), np.zeros(N)
        self.pend = np.zeros(0)
        f = np.fft.rfftfreq(N, 1 / HZ)
        self.corte = np.clip((f - GRAVE * .7) / (GRAVE * .3), 0, 1)
        self.g = np.ones(len(f))
        self.hist, self.n = np.zeros((125, len(f))), 0
        self.ruido = np.zeros(len(f))

    def __call__(self, x):
        """Entra y sale float32; sale con 24 ms de retraso y en múltiplos de 128 muestras."""
        self.pend = np.concatenate([self.pend, x])
        r = []
        while len(self.pend) >= H:
            self.ent = np.concatenate([self.ent[H:], self.pend[:H]])
            self.pend = self.pend[H:]
            s = np.fft.rfft(self.ent * self.v) * self.corte
            a = np.abs(s)
            if self.n % 4 == 0:
                self.hist[self.n // 4 % 125] = a
                if self.n % 32 == 0:
                    self.ruido = np.percentile(self.hist[:min(self.n // 4 + 1, 125)], 40, axis=0) * 1.12
            self.n += 1
            self.g = .5 * self.g + .5 * np.maximum(1 - FUERZA * self.ruido / (a + 1e-9), PISO)
            self.sal = np.concatenate([self.sal[H:], np.zeros(H)]) + np.fft.irfft(s * self.g) * self.v
            r.append(self.sal[:H] / 1.5)
        return np.concatenate(r).astype(np.float32) if r else np.zeros(0, np.float32)
