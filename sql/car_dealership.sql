DROP DATABASE IF EXISTS car_dealership;
CREATE DATABASE car_dealership CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE car_dealership;

-- 1. Core Tables
CREATE TABLE Brand (
    brand_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Customer (
    customer_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(80) NOT NULL,
    phone VARCHAR(15) NOT NULL UNIQUE,
    email VARCHAR(80)
);

CREATE TABLE Employee (
    emp_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(80) NOT NULL,
    role VARCHAR(30) NOT NULL,
    salary DECIMAL(10,2) NOT NULL
);

CREATE TABLE Car (
    car_id INT PRIMARY KEY AUTO_INCREMENT,
    brand_id INT NOT NULL,
    model VARCHAR(50) NOT NULL,
    year INT NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'Available',
    FOREIGN KEY (brand_id) REFERENCES Brand(brand_id)
);

CREATE TABLE Sale (
    sale_id INT PRIMARY KEY AUTO_INCREMENT,
    car_id INT NOT NULL UNIQUE,
    customer_id INT NOT NULL,
    emp_id INT NOT NULL,
    sale_date DATE NOT NULL,
    total DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (car_id) REFERENCES Car(car_id),
    FOREIGN KEY (customer_id) REFERENCES Customer(customer_id),
    FOREIGN KEY (emp_id) REFERENCES Employee(emp_id)
);

CREATE TABLE Payment (
    payment_id INT PRIMARY KEY AUTO_INCREMENT,
    sale_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    pay_date DATE NOT NULL,
    method VARCHAR(20) NOT NULL,
    FOREIGN KEY (sale_id) REFERENCES Sale(sale_id) ON DELETE CASCADE
);

-- 2. Triggers (keep Car.status accurate on Sale insert and delete)
DELIMITER //

CREATE TRIGGER after_sale_insert
AFTER INSERT ON Sale
FOR EACH ROW
BEGIN
    UPDATE Car SET status = 'Sold' WHERE car_id = NEW.car_id;
END //

CREATE TRIGGER after_sale_delete
AFTER DELETE ON Sale
FOR EACH ROW
BEGIN
    UPDATE Car SET status = 'Available' WHERE car_id = OLD.car_id;
END //

-- 3. Stored Procedure (atomic sale + first payment)
CREATE PROCEDURE sell_car(
    IN p_car INT,
    IN p_cust INT,
    IN p_emp INT,
    IN p_amount DECIMAL(10,2),
    IN p_method VARCHAR(20)
)
BEGIN
    DECLARE v_price DECIMAL(10,2);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    SELECT price INTO v_price FROM Car WHERE car_id = p_car;
    INSERT INTO Sale (car_id, customer_id, emp_id, sale_date, total)
    VALUES (p_car, p_cust, p_emp, CURDATE(), v_price);
    INSERT INTO Payment (sale_id, amount, pay_date, method)
    VALUES (LAST_INSERT_ID(), p_amount, CURDATE(), p_method);
    COMMIT;
END //

DELIMITER ;

-- 4. Indexes
CREATE INDEX idx_car_model ON Car(model);
CREATE INDEX idx_car_status ON Car(status);
CREATE INDEX idx_customer_phone ON Customer(phone);

-- 5. View
CREATE VIEW available_cars AS
SELECT c.car_id, b.name AS brand, c.model, c.year, c.price
FROM Car c
JOIN Brand b ON c.brand_id = b.brand_id
WHERE c.status = 'Available';

-- 6. Sample Data
INSERT INTO Brand (name) VALUES
('Toyota'), ('Hyundai'), ('Nissan'), ('Lexus'), ('Ford'), ('GMC'), ('Honda');

INSERT INTO Customer (name, phone, email) VALUES
('Abdullah Alharbi', '0501111111', 'abdullah@example.com'),
('Khalid Alqahtani', '0502222222', 'khalid@example.com'),
('Nasser Alotaibi',  '0553482190', 'nasser.otaibi@example.com'),
('Maha Alshehri',    '0561928475', 'maha.shehri@example.com');

INSERT INTO Employee (name, role, salary) VALUES
('Ahmed Almutairi',  'Salesperson', 7000),
('Faisal Alsubaie',  'Manager',     12000),
('Fares Alzahrani',  'Salesperson', 7800),
('Mohammed Alyousef','Salesperson', 7500);

INSERT INTO Car (brand_id, model, year, price) VALUES
(1, 'Camry',        2024,  98000),
(2, 'Sonata',       2023,  85000),
(3, 'Patrol',       2024, 320000),
(1, 'Land Cruiser', 2025, 345000),
(4, 'ES 350',       2025, 224000),
(5, 'Bronco',       2024, 238000),
(6, 'Yukon Denali', 2025, 368000),
(2, 'Palisade',     2024, 179000),
(3, 'Altima',       2024, 109000),
(4, 'LX 600',       2025, 515000),
(7, 'Accord',       2023, 132000);

-- Sample sales using the stored procedure
CALL sell_car(2, 1, 1,  85000, 'Cash');
CALL sell_car(8, 3, 3, 100000, 'Bank Transfer');
CALL sell_car(9, 4, 4, 109000, 'Financing');
INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (2, 40000, CURDATE(), 'Card');
