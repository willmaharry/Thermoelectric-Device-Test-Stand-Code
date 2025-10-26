############################## Initializing ################################# 
print('Initializing...')
import time
import serial
import pyvisa
import os 
import csv 
#import matplotlib.pyplot as plt
import threading
import sys
import math

############################## User defined parameters ################################# 

#COM port for the arduino
com_port = "COM50"

#How long should the test last? (in minutes)
test_time_min = 20


#How many samples per second?
sampling_rate = 1 #MAX 5 SAMPLES/SECOND

sampling_time = 1/sampling_rate #Sampling time is used later

############################## Setting up Keithley ################################# 

## Setup Keithley
instrument_address = 'GPIB0::2::INSTR'
#gpib_ctypes.gpib.gpib._load_lib(filename)
try:
    multimeter = pyvisa.ResourceManager().open_resource(instrument_address) # Connect to the keithley and set it to a variable named multimeter.
    print(multimeter.query("*IDN?"))
    multimeter.write(':ROUTe:TERMinals FRONt') # Open all card channels and thereby set the keithley to measure the front panel inputs.
except Exception as e:
    print('')
    print('ERROR: Could not connect to Keithley 2401 Sourcemeter, please check connection and try again.')
    sys.exit(0)   #Breaks the program


############################## Setting up Arduino Serial Monitor ################################# 

try:
    #Make sure you input the correct port!
    arduinoData = serial.Serial(com_port,115200)
    time.sleep(2)
    print('Connected to Arduino Uno')
except Exception as e:
    print('')
    print('ERROR: Could not connect to Arduino Uno, please close Serial Monitor, check connection and try again.')
    sys.exit(0)   #Breaks the program

#Now, we tell the arduino to reset in case it was already running
message = 'RESET: \n'  #Make sure to include': ' after the message type!
arduinoData.write(message.encode())

############################## Defining Keithley Functions ################################# 

def read_resistance():
    #########   Read resistance    #########
    multimeter.write("*CLS")                # Clear status / errors
    multimeter.write("*RST")                # Reset

    multimeter.write(":SENS:FUNC 'RES'")    # Set to resistance sensing mode
    multimeter.write(":FORM:ELEM RES")      # Format output to just resistance value
    multimeter.write(":OUTP ON")            # Turn the multimeter on
    multimeter.write(":INIT")               # Trigger a reading
    resistance = multimeter.query(":READ?")
    ##print(f"Resistance: {R.strip()} Ohms")
    multimeter.write(":OUTP OFF")           # Turn the multimeter off 
    return float(resistance)


def configure_voltage_sens():
    multimeter.write("*CLS")                # Clear status / errors
    multimeter.write("*RST")                # Reset

    multimeter.write(":SOUR:FUNC CURR")       # We plan to source ZERO current
    multimeter.write(":SENS:FUNC 'VOLT'")

    multimeter.write(":SOUR:CURR:RANG MIN")
    multimeter.write(":SOUR:CURR:LEV 0") 

    multimeter.write(":SENS:VOLT:RANG:AUTO ON") # Set the compliance range of the Voltage
    multimeter.write(":FORM:ELEM VOLT")         # Set the units to volts


def configure_voltage_source(applied_voltage):
    multimeter.write("*CLS")                # Clear status / errors
    multimeter.write("*RST")                # Reset

    multimeter.write(":SENS:FUNC 'CURR'")  # We also want to sense current
    multimeter.write(":SENS:CURR:PROT 1") # Set the compliance range of the current to 1A
    multimeter.write(":FORM:ELEM CURR")
    
    multimeter.write(":SOUR:FUNC VOLT")       # We plan to source voltage
    multimeter.write(":SOUR:VOLT:LEV "+ str(applied_voltage)) 
    multimeter.write(":SENS:VOLT:RANG:AUTO ON") 


def configure_current_source(applied_current):
    multimeter.write("*CLS")                # Clear status / errors
    multimeter.write("*RST")                # Reset

    multimeter.write(":SENS:FUNC 'VOLT'")  # We also want to sense voltage
    multimeter.write(":SENS:VOLT:PROT 10") # Set the compliance range of the current to 10V
    multimeter.write(":FORM:ELEM VOLT")
    
    multimeter.write(":SOUR:FUNC CURR")       # We plan to source current this time
    multimeter.write(":SOUR:CURR:LEV "+ str(applied_current)) 
    multimeter.write(":SENS:CURR:RANG:AUTO ON") 


def read_voltage():
    ### Read voltage from multimeter ###
    #multimeter.write(":INIT")
    voltage = multimeter.query(":READ?")
    return float(voltage)-0.000103 #Subtract 0.1mv because this is the base multimeter value
    
def read_current():
    ### Apply power to the TED ###
    #multimeter.write(":INIT")
    current = multimeter.query(":READ?")
    return float(current)


############################## Defining arduino functions ################################# 

def read_temperature():
    arduinoData.write(b"TEMPERATURE: \n") 
    
    while(arduinoData.inWaiting() == 0):
        pass

    #print("Recieving??")
    dataPacket = arduinoData.readline()
    dataPacket = str(dataPacket,'utf-8')
    dataPacket = dataPacket.strip('\r\n')
    #print(dataPacket)

    splitPacket = dataPacket.split(",")
    hot_temp = float(splitPacket[0])
    cold_temp = float(splitPacket[1])
    temperature_gradient = float(splitPacket[2])

    return hot_temp, cold_temp, temperature_gradient

def gradient(testing_mode):
     #message2 = 'RESET: \r' #R for reset
    if testing_mode == 'EH':
        target_gradient = -1
        while int(target_gradient) < 0 or int(target_gradient) > 30:
                target_gradient = input('Enter desired temperature gradient (0-30 C):').strip()
                if 0 <= int(target_gradient) <= 30:
                    message = 'GRADIENT: '+ target_gradient + '\n'
                    arduinoData.write(message.encode())
                else:
                    print(target_gradient + " is not a valid response, please input a value between 0 and 30.")
    elif testing_mode == 'TR':
        message = 'GRADIENT: 0.0\n'
        arduinoData.write(message.encode())

    while(arduinoData.inWaiting() == 0):
        pass

    dataPacket = arduinoData.readline()
    dataPacket = str(dataPacket,'utf-8')
    dataPacket = dataPacket.strip('\r\n')
    print("Changing temperature to " + dataPacket + " C...")
    return dataPacket

def send_mode(testing_mode):
    message = 'MODE: '+ testing_mode + '\n'
    arduinoData.write(message.encode())

    while(arduinoData.inWaiting() == 0):
        pass

    dataPacket = arduinoData.readline()
    dataPacket = str(dataPacket,'utf-8')
    dataPacket = dataPacket.strip('\r\n')
    print(dataPacket + " mode has been configured.")


############################## Determining Testing Mode ################################# 
time.sleep(2) # Give the arduino time to reset
print("=======================")

check2 = 'NO'
testing_mode = "NO"

while testing_mode != 'EH' and testing_mode != 'TR':
    testing_mode = input("Are you testing Energy Harvesting (EH) or Thermoregulation (TR)? ").strip().upper()

    if testing_mode == 'EH':
        ######## Ask for the desired temperature gradient ########
        target_gradient = gradient(testing_mode)

        ######## Determine VOC or Power ######
        print("=======================")
        EH_mode = input("Would you like to measure open circuit voltage (VOC) or power (POW)?").strip().upper()
        while EH_mode != 'VOC' and EH_mode != 'POW':
            print("'"+EH_mode+"' is not a valid response. Please enter 'VOC' or 'POW'")
            EH_mode = input("Would you like to measure open circuit voltage (VOC) or power (POW)?").strip().upper()

        ######## Read resistance from sourcemeter ########
        if EH_mode == 'POW':
            input("Flip switch to 'R', press return to continue.")
            while check2 == 'NO':
                load_resistance = read_resistance()
                print("The load resistance is: " + str(load_resistance) + " Ohms")
                print("If this is not the desired resistance, enter 'NO' ")
                check2 = input("Otherwise, press return to continue:").strip().upper()
        elif EH_mode == 'VOC':
            input("Unplug any load, press return to continue.")
        configure_voltage_sens()
    
    elif testing_mode == 'TR':
        ######## set the desired temperature gradient ########
        target_gradient = gradient(testing_mode)

        ######## Set desired power output sourcemeter ########
        print("=======================")
        TR_mode = input("Would you like to apply a constant current (CUR), a constant voltage (VOL), or a constant power (POW) to the TED? ").strip().upper()
        while TR_mode != 'CUR' and TR_mode != 'POW' and TR_mode != 'VOL':
            print("'"+TR_mode+"' is not a valid response. Please enter 'CUR' or 'POW' or 'VOL'")
            TR_mode = input("Would you like to apply a constant current (CUR), a constant voltage (VOL), or a constant power (POW) to the TED? ").strip().upper()

        if TR_mode == 'POW':
            power_applied = float(input("What power would you like to apply to the TED? (Watts): "))
            input("Unplug any load, Flip switch to 'Closed (V)', and press any key to continue ")
            ted_resistance = read_resistance()
            print("The TED resistance is: " + str(ted_resistance) + " Ohms")
            applied_voltage = round(math.sqrt(power_applied * ted_resistance),4)
            print("For a power of approximately " + str(power_applied) + " Watts, Sourcemeter will apply a constant voltage of: "+ str(applied_voltage) + " V")
            input("Press return to continue.")

            configure_voltage_source(applied_voltage)
        
        elif TR_mode == 'VOL':
            applied_voltage = float(input("What voltage would you like to apply to te TED? (Volts)"))
            configure_voltage_source(applied_voltage)

        elif TR_mode == 'CUR':
            applied_current = float(input("What current would you like to apply to the TED? (Amps): "))
            configure_current_source(applied_current)

    else:
        print("'"+testing_mode+"' is not a valid resoponse, please input either 'EH' or 'TR' ")



############################## Setting up File Output ################################# 

# Make sure to update the file name
print("=======================")
filename = input("Output filename: ")
filename += '.csv'

## defining the csv file for storing data
cur_filepath = os.path.dirname(os.path.realpath('__file__')) # get the path to the folder where you are working at 
#print cur_filepath
splitted = cur_filepath.split('\\')
#print splitted
n = len(splitted)
#print n
cur_dir = ''.join((dir+'/') for dir in splitted[:n])
#print cur_dir
exportFileDir = cur_dir + str(filename)
print("Will write csv file to " + str(exportFileDir))

def write_to_csv(filename, mode, rows):
    with open(filename, mode, newline='') as csvfile:  
            # creating a csv writer object  
            csvwriter = csv.writer(csvfile)
            csvwriter.writerows(rows)
            ## Add line to append to an existing code 

##############################  Setting up File Header #################################
mode = 'w'
if testing_mode == 'EH':
    if EH_mode == 'POW':
        fields = ['Time [s]', 'Hot Temp [C]', 'Cold Temp [C]', 'Temp Gradient [C]', 'Voltage [V]', 'Resistance [Ohm]', 'Output Power [W]']  
    elif EH_mode == 'VOC':
        fields = ['Time [s]', 'Hot Temp [C]', 'Cold Temp [C]', 'Temp Gradient [C]', 'Open Circuit Voltage [V]']  

elif testing_mode == 'TR':
    fields = ['Time [s]', 'Hot Temp [C]', 'Cold Temp [C]', 'Temp Gradient [C]', 'Voltage [V]', 'Current [A]', 'TED Resistance [Ohm]', 'Input Power [W]'] 

with open(filename, 'w', newline='') as csvfile: 
    # creating a csv writer object  
    csvwriter = csv.writer(csvfile)
    csvwriter.writerow(fields)

############################## Waiting for the plate to heat up ################################# 
print("=======================")
print("Heating up...")
hot_temp, cold_temp, temperature_gradient = read_temperature() #read temperature from arduino

success_count = 0
# The system will only proceed if it can maintain a constant temp gradient for 15 seconds

while success_count < 3:
    hot_temp, cold_temp, temperature_gradient = read_temperature() #read temperature from arduino
    print("Temperature gradient: " + str(temperature_gradient) + " C")
    error = abs(temperature_gradient - float(target_gradient))
    if error <= 0.1:
        success_count = success_count + 1
    elif error > 0.1:
        success_count = 0

    time.sleep(3)

    #If you want to bypass the waiting period, uncomment the following line:
    #success_count = 3

print("Ready for testing!")

############################## Conducting the actual test ################################# 
print("=======================")
#Make sure that the switch is correct for EH mode

input("Flip switch to 'Closed (V)', press any key to begin testing")
print("Testing in progress...")

t = time.time()
endtime = t + 60 * test_time_min

send_mode(testing_mode) # Let the arduino know which mode it should be in

multimeter.write(":OUTP ON")    
last_time = time.time() - t

try:
    mode = 'a'

    while (time.time() < endtime):

        ti = time.time() - t #get the current time
        
        if sampling_time - (ti - last_time) < 0.00001: #If the time is right...
            
            ######## Read from arduino ######
            hot_temp, cold_temp, temperature_gradient = read_temperature()
            
            ######## Read from sourcemeter ########
            if testing_mode == 'EH':
                voltage = read_voltage()
                if EH_mode == 'POW':
                    power_generated = (voltage * voltage) / load_resistance
                    rows = [[round(ti,4), hot_temp, cold_temp, temperature_gradient, voltage, load_resistance, power_generated]]
                elif EH_mode == 'VOC':
                    rows = [[round(ti,4), hot_temp, cold_temp, temperature_gradient, voltage]]

            elif testing_mode == 'TR':
                if TR_mode == 'POW' or TR_mode == 'VOL':
                    current = read_current()
                    ted_resistance = round(applied_voltage / current,3)
                    actual_power_applied = round(applied_voltage * current,3)
                    rows = [[round(ti,4), hot_temp, cold_temp, temperature_gradient, applied_voltage, current, ted_resistance, actual_power_applied]]

                elif TR_mode == 'CUR':
                    voltage = read_voltage()
                    ted_resistance = round(voltage / applied_current,3)
                    actual_power_applied = round(voltage * applied_current,3)
                    rows = [[round(ti,4), hot_temp, cold_temp, temperature_gradient, voltage, applied_current, ted_resistance, actual_power_applied]]

                    
            write_to_csv(filename, mode, rows)
            print(rows)

            last_time = round(ti,1)
        
        

    multimeter.write(":OUTP OFF") 
    print("Test Complete!")
    sys.exit(0)   #Breaks the program

except KeyboardInterrupt:
    print("Press ctrl-c to terminate while statement")
    pass