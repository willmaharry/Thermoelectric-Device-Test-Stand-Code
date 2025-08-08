// --------------------
// Written by: Will Maharry, Additive Assembly Lab
// Date: 8/4/2025
// For use with: Thermoelectric Device Testing Rig
// Doccumentation: See _____________________
// --------------------

#include <Adafruit_MAX31865.h>

//Set up the RTDs
Adafruit_MAX31865 hotplate_RTD = Adafruit_MAX31865(10, 11, 12, 13); //CS, SDI, SDO, CLK
Adafruit_MAX31865 coldplate_RTD = Adafruit_MAX31865(9, 11, 12, 13); //CS, SDI, SDO, CLK

//Define the necessary reference values for the RTDs
#define RREF1      430.0
#define RREF2      434.3   //The reference resistor for the 2nd RTD isn't exactly 430.0
#define RNOMINAL   100.0   //Resistance at 0 C

//Define serial communication strings
String incoming_data_str;
String data_type;

//Define heater parameters
int heater_pwm_pin = 5;
String mode_str = "EH"; // Automatically sets up in energy harvesting mode to achieve a temp gradient of 0

//Define PID parameters
String target_gradient_str; //Set a default temp gradient to 10 for now
float target_gradient = 0;

float temp_gradient = 0.0;
float PID_error = 0;
float previous_error = 0;
float PID_value = 0;

float Time, last_time, elapsed_time;

//PID constants
float kp = 2200; //proportional
float ki = 10;   //integral
float kd = 4000; //derivative
float PID_p = 0;  float PID_i = 0; float PID_d = 0;

//Define the two temperatures
float hotplate_temp; 
float coldplate_temp;

//Define the reset function
void(* reset_function) (void) = 0;

void setup() {
  Serial.begin(115200);
  while (!Serial) delay(10);

  //Initialize the RTDs
  hotplate_RTD.begin(MAX31865_3WIRE);
  coldplate_RTD.begin(MAX31865_3WIRE);

  pinMode(heater_pwm_pin, OUTPUT);
}

void loop() {

//If the arduino detects data being sent by the python script, it figures out what type of data it is, and then stores it appropriately.
  if (Serial.available() > 0) { 

    incoming_data_str = Serial.readStringUntil('\n'); //Reads data until '\n', then moves on immediately
    int semicolon_position = incoming_data_str.indexOf(':'); //Gets the position of the semicolon
    data_type = incoming_data_str.substring(0,semicolon_position); //Isolates the data type character

    //If the incoming message is a gradient
    if (data_type == "GRADIENT"){
      target_gradient_str = incoming_data_str.substring(semicolon_position+2); //Everything after the ': ' is the message
      target_gradient = target_gradient_str.toInt();
      Serial.println(target_gradient);
    } 

    //If the incoming message is a call to reset
    else if (data_type == "RESET") {
      reset_function();
      //Serial.println("Reset!!");
    }

    //If the message is asking for temperature data
    else if (data_type == "TEMPERATURE") {
      Serial.print(hotplate_temp); Serial.print(","); Serial.print(coldplate_temp); Serial.print(","); Serial.println(temp_gradient);
      //Serial.print(PID_value); Serial.print(","); Serial.println(PID_error);
    }

    else if (data_type == "MODE") {
      mode_str = incoming_data_str.substring(semicolon_position+2); //Everything after the ': ' is the message
      Serial.println(mode_str);
    }
    else {}
  }

  hotplate_temp = hotplate_RTD.temperature(RNOMINAL, RREF1);
  coldplate_temp = coldplate_RTD.temperature(RNOMINAL, RREF2);
  temp_gradient = hotplate_temp - coldplate_temp;

  //We want to control the heater if and only if we're in Energy Harvesting mode.
  if (mode_str == "EH"){
    PID_error = target_gradient - temp_gradient;

    //Calculate the PID constants
    PID_p = kp * PID_error;


    last_time = Time;
    Time = millis();
    elapsed_time = (Time - last_time) / 1000;
    
    if (abs(PID_error) < 1){
      PID_i = PID_i + (ki * PID_error * elapsed_time);
      PID_d = kd*((PID_error - previous_error)/elapsed_time);
    }

    

    PID_value = PID_p + PID_i + PID_d;

    PID_value = constrain(PID_value, 0, 255);
    analogWrite(heater_pwm_pin, PID_value);

    previous_error = PID_error;
    
    // Troubleshooting:
    //Serial.print(PID_value); Serial.print(", ");
    //Serial.print(PID_p); Serial.print(", "); 
    //Serial.print(PID_i); Serial.print(", "); 
    //Serial.print(PID_d); Serial.print(", "); 
    //Serial.println(temp_gradient);
  }
  
}
