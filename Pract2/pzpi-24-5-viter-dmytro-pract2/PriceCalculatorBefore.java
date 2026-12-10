package org.example;

public class PriceCalculatorBefore {
    public double applyAdjustment(double price, String operationType, double value) {
        if ("DISCOUNT".equals(operationType)) {
            return price - value;
        } else if ("TAX".equals(operationType)) {
            return price + value;
        }
        throw new IllegalArgumentException("Unknown operation: " + operationType);
    }
}