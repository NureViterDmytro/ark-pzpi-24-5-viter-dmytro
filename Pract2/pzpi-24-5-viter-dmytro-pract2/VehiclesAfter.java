package org.example;

class VehicleAfter {
    protected String registrationNumber;

    public String getRegistrationNumber() {
        return registrationNumber;
    }
}

class CarAfter extends VehicleAfter {
}

class MotorcycleAfter extends VehicleAfter {
}