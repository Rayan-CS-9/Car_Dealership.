-- Optional Web Portal Add-on (Car photos + MySQL app user)
USE car_dealership;

CREATE TABLE IF NOT EXISTS CarMedia (
    car_id INT PRIMARY KEY,
    image_file VARCHAR(120) NOT NULL,
    body_type VARCHAR(30) DEFAULT 'Sedan',
    exterior_color VARCHAR(40) DEFAULT 'Pearl White',
    engine_spec VARCHAR(60) DEFAULT '2.5L 4-Cylinder',
    mileage_km INT DEFAULT 0,
    FOREIGN KEY (car_id) REFERENCES Car(car_id) ON DELETE CASCADE
);

REPLACE INTO CarMedia (car_id, image_file, body_type, exterior_color, engine_spec, mileage_km) VALUES
(1,  'toyota-camry.jpg',       'Sedan',    'Celestial Silver', '2.5L Hybrid · 225 hp', 0),
(2,  'hyundai-sonata.jpg',     'Sedan',    'Pearl White',      '2.5L GDI · 191 hp',    4200),
(3,  'nissan-patrol.jpg',      'SUV',      'Pearl White',      '5.6L V8 · 400 hp',     0),
(4,  'toyota-landcruiser.jpg', 'SUV',      'Precious Silver',  '3.5L Twin-Turbo V6',   0),
(5,  'lexus-es350.jpg',        'Luxury',   'Eminent White',    '3.5L V6 · 302 hp',     0),
(6,  'ford-bronco.jpg',        'Off-Road', 'Eruption Green',   '2.7L EcoBoost V6',     1850),
(7,  'gmc-yukon.jpg',          'SUV',      'Onyx Black',       '6.2L V8 · 420 hp',     0),
(8,  'hyundai-palisade.jpg',   'SUV',      'Abyss Black',      '3.8L V6 · 291 hp',     2100),
(9,  'nissan-altima.jpg',      'Sedan',    'Gun Metallic',     '2.5L DOHC · 188 hp',   0),
(10, 'lexus-lx600.jpg',        'Luxury',   'Manganese Luster', '3.5L Twin-Turbo V6',   0),
(11, 'honda-accord.jpg',       'Sedan',    'Platinum White',   '1.5L Turbo · 192 hp',  0);

CREATE USER IF NOT EXISTS 'dealership'@'localhost' IDENTIFIED BY 'Dealership#2026';
GRANT ALL PRIVILEGES ON car_dealership.* TO 'dealership'@'localhost';
FLUSH PRIVILEGES;
