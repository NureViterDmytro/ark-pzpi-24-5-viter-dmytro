package org.example;

public class PriceCalculatorAfter {
    public double applyDiscount(double price, double discountAmount) {
        return price - discountAmount;
    }

    public double applyTax(double price, double taxAmount) {
        return price + taxAmount;
    }
}
