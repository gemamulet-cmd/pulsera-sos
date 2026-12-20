
int estadoAnterior = HIGH;
bool ledEncendido = false;
unsigned long inicioLed = 0;

void setup() {
    Serial.begin(115200);

    pinMode(18, INPUT_PULLUP);
    pinMode(23, OUTPUT);
    digitalWrite(23, LOW);

    Serial.println("Sistema SOS iniciado");
}

void loop() {
    int estado = digitalRead(18);

    if (estado == LOW && estadoAnterior == HIGH) {
        Serial.println("SOS ACTIVADO");

        digitalWrite(23, HIGH);
        ledEncendido = true;
        inicioLed = millis();
    }

    if (ledEncendido && millis() - inicioLed >= 3000) {
        digitalWrite(23, LOW);
        ledEncendido = false;
    }

    estadoAnterior = estado;

    delay(50);
}
