-- Quick Demo Queries for Presentation
USE car_dealership;

-- 1. Show available cars using the View
SELECT * FROM available_cars;

-- 2. Show indexes on Car
SHOW INDEX FROM Car;

-- 3. Sell Car #1 (runs transaction + after_sale_insert trigger -> Sold)
CALL sell_car(1, 2, 1, 98000, 'Cash');
SELECT car_id, model, status FROM Car WHERE car_id = 1;
SELECT * FROM Payment;

-- 4. Delete Sale (ON DELETE CASCADE deletes its Payment + after_sale_delete -> Available)
DELETE FROM Sale WHERE car_id = 1;
SELECT car_id, model, status FROM Car WHERE car_id = 1;
SELECT * FROM Payment;
