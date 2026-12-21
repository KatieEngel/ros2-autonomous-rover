// --- Pin Definitions ---
// Motor A (Left)
const int enA = 9;
const int in1 = 8;
const int in2 = 7;

// Motor B (Right)
const int enB = 10; // CHANGED: Moved from 3 to 10 to free up interrupt pin!
const int in3 = 5;
const int in4 = 4;

// --- Robot Parameters ---
// (We will tune these later to match your physical robot)
const float MAX_SPEED_PWM = 255.0; // Maximum PWM value

// --- Encoder Pins & Variables ---
const int encLeftA = 2;  // Hardware Interrupt 0
const int encLeftB = 11;
const int encRightA = 3; // Hardware Interrupt 1
const int encRightB = 12;

volatile long leftTicks = 0;
volatile long rightTicks = 0;

unsigned long lastTelemetryTime = 0; // Timer for sending data back

void setup() {
  // Initialize Serial Communication (Baud rate must match the Pi)
  Serial.begin(115200);

  // --- Encoder Setup ---
  pinMode(encLeftA, INPUT_PULLUP);
  pinMode(encLeftB, INPUT_PULLUP);
  pinMode(encRightA, INPUT_PULLUP);
  pinMode(encRightB, INPUT_PULLUP);

  // Attach the interrupts to trigger the counting functions when the wheel spins
  attachInterrupt(digitalPinToInterrupt(encLeftA), countLeft, RISING);
  attachInterrupt(digitalPinToInterrupt(encRightA), countRight, RISING);

  // Set all the motor control pins as outputs
  pinMode(enA, OUTPUT);
  pinMode(enB, OUTPUT);
  pinMode(in1, OUTPUT);
  pinMode(in2, OUTPUT);
  pinMode(in3, OUTPUT);
  pinMode(in4, OUTPUT);

  // Ensure motors are stopped on boot
  stopMotors();
}

void loop() {
  // Check if the Raspberry Pi sent a command over USB
  if (Serial.available() > 0) {
    // Read the incoming string until a newline character '\n'
    String command = Serial.readStringUntil('\n');
    command.trim(); // Remove any extra whitespace

    // Process the command (Format expected: "L_PWM,R_PWM")
    // Example: "200,200" (Forward), "-150,150" (Spin Left), "0,0" (Stop)
    processCommand(command);
  }

  // --- Send Telemetry Data (Encoder Ticks) ---
  unsigned long currentTime = millis();
  if (currentTime - lastTelemetryTime >= 100) { // Send every 100ms (10Hz)
    lastTelemetryTime = currentTime;
    
    // Safely grab the volatile variables by briefly pausing interrupts
    noInterrupts();
    long currentLeft = leftTicks;
    long currentRight = rightTicks;
    interrupts();

    // Send over USB. Format: "E,left_ticks,right_ticks"
    Serial.print("E,");
    Serial.print(currentLeft);
    Serial.print(",");
    Serial.println(currentRight);
  }
}

// --- Helper Functions ---

void processCommand(String cmd) {
  // Find the comma separating the left and right values
  int commaIndex = cmd.indexOf(',');
  
  if (commaIndex > 0) {
    // Extract the left and right PWM strings and convert to integers
    String leftStr = cmd.substring(0, commaIndex);
    String rightStr = cmd.substring(commaIndex + 1);
    
    int leftPwm = leftStr.toInt();
    int rightPwm = rightStr.toInt();

    // Command the motors
    setMotorSpeeds(leftPwm, rightPwm);
  }
}

void setMotorSpeeds(int leftPwm, int rightPwm) {
  // Constrain values to be safe (-255 to 255)
  leftPwm = constrain(leftPwm, -255, 255);
  rightPwm = constrain(rightPwm, -255, 255);

  // --- Set Left Motor ---
  if (leftPwm > 0) {
    digitalWrite(in1, HIGH);
    digitalWrite(in2, LOW);
  } else if (leftPwm < 0) {
    digitalWrite(in1, LOW);
    digitalWrite(in2, HIGH);
  } else {
    digitalWrite(in1, LOW);
    digitalWrite(in2, LOW);
  }
  analogWrite(enA, abs(leftPwm));

  // --- Set Right Motor ---
  if (rightPwm > 0) {
    digitalWrite(in3, HIGH);
    digitalWrite(in4, LOW);
  } else if (rightPwm < 0) {
    digitalWrite(in3, LOW);
    digitalWrite(in4, HIGH);
  } else {
    digitalWrite(in3, LOW);
    digitalWrite(in4, LOW);
  }
  analogWrite(enB, abs(rightPwm));
}

void stopMotors() {
  setMotorSpeeds(0, 0);
}

// --- Encoder Interrupt Service Routines (ISRs) ---
void countLeft() {
  // Read Pin B to determine if spinning forward or backward
  if (digitalRead(encLeftB) == HIGH) {
    leftTicks--;
  } else {
    leftTicks++;
  }
}

void countRight() {
  if (digitalRead(encRightB) == HIGH) {
    rightTicks++;
  } else {
    rightTicks--;
  }
}