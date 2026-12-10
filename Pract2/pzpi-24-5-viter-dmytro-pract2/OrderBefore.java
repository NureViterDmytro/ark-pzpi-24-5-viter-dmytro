package org.example;

public class OrderBefore {
    private String orderId;
    private double totalAmount;

    public OrderBefore(String orderId, double totalAmount) {
        this.orderId = orderId;
        this.totalAmount = totalAmount;
    }

    public String getOrderId() {
        return orderId;
    }

    //Дозволяє змінити ID після створення замовлення(зайвий сеттер)
    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public double getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(double totalAmount) {
        this.totalAmount = totalAmount;
    }
}