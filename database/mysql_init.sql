-- =====================================================================
-- LaunchLedger - MySQL initialization script (CS306 Phase 3, Group 15)
-- Creates the Phase 2 schema (unchanged) and loads sample data.
-- Run:  mysql -u root -p < database/mysql_init.sql
--   or: python init_db.py
-- =====================================================================

DROP DATABASE IF EXISTS LaunchLedger;
CREATE DATABASE LaunchLedger;
USE LaunchLedger;

-- ---------------------------------------------------------------------
-- Schema (identical to phase2_createtable_statements.sql)
-- ---------------------------------------------------------------------
CREATE TABLE Role (
    role_id INT PRIMARY KEY,
    role_name VARCHAR(100) NOT NULL
);

CREATE TABLE Budget (
    b_id INT PRIMARY KEY,
    b_amount REAL NOT NULL
);

CREATE TABLE Department (
    dep_id INT PRIMARY KEY,
    dep_name VARCHAR(100) NOT NULL,
    b_id INT NOT NULL UNIQUE,
    FOREIGN KEY (b_id)
        REFERENCES Budget (b_id)
);

CREATE TABLE Employee (
    emp_id INT PRIMARY KEY,
    emp_name VARCHAR(100) NOT NULL,
    emp_email VARCHAR(150) UNIQUE,
    role_id INT NOT NULL,
    dep_id INT NOT NULL,
    FOREIGN KEY (role_id)
        REFERENCES Role (role_id),
    FOREIGN KEY (dep_id)
        REFERENCES Department (dep_id)
);

CREATE TABLE Invester (
    inv_id INT PRIMARY KEY,
    inv_name VARCHAR(100) NOT NULL,
    contact_info VARCHAR(150)
);

CREATE TABLE contacts (
    emp_id INT,
    inv_id INT,
    PRIMARY KEY (emp_id , inv_id),
    FOREIGN KEY (emp_id)
        REFERENCES Employee (emp_id)
        ON DELETE CASCADE,
    FOREIGN KEY (inv_id)
        REFERENCES Invester (inv_id)
        ON DELETE CASCADE
);

CREATE TABLE Payments (
    p_id INT PRIMARY KEY,
    p_amount REAL NOT NULL,
    p_date DATE NOT NULL,
    payment_method VARCHAR(50),
    inv_id INT NULL,
    FOREIGN KEY (inv_id)
        REFERENCES Invester (inv_id)
        ON DELETE SET NULL
);

CREATE TABLE Receipts (
    receipt_id INT PRIMARY KEY,
    r_date DATE,
    document_link VARCHAR(255),
    p_id INT NOT NULL UNIQUE,
    FOREIGN KEY (p_id)
        REFERENCES Payments (p_id)
        ON DELETE CASCADE
);

CREATE TABLE Subscription (
    sub_id INT PRIMARY KEY,
    sub_category VARCHAR(100),
    payment_method VARCHAR(50)
);

CREATE TABLE has3 (
    dep_id INT,
    sub_id INT,
    PRIMARY KEY (dep_id , sub_id),
    FOREIGN KEY (dep_id)
        REFERENCES Department (dep_id)
        ON DELETE CASCADE,
    FOREIGN KEY (sub_id)
        REFERENCES Subscription (sub_id)
        ON DELETE CASCADE
);

CREATE TABLE paid_by2 (
    sub_id INT,
    p_id INT,
    PRIMARY KEY (sub_id , p_id),
    FOREIGN KEY (sub_id)
        REFERENCES Subscription (sub_id)
        ON DELETE CASCADE,
    FOREIGN KEY (p_id)
        REFERENCES Payments (p_id)
        ON DELETE CASCADE
);

CREATE TABLE allocated_from (
    b_id INT,
    p_id INT,
    PRIMARY KEY (b_id , p_id),
    FOREIGN KEY (b_id)
        REFERENCES Budget (b_id)
        ON DELETE CASCADE,
    FOREIGN KEY (p_id)
        REFERENCES Payments (p_id)
        ON DELETE CASCADE
);

CREATE TABLE Expense_Request (
    er_id INT PRIMARY KEY,
    er_date DATE NOT NULL,
    er_status VARCHAR(50),
    er_amount REAL NOT NULL,
    er_category VARCHAR(100),
    description VARCHAR(200),
    emp_id INT NOT NULL,
    FOREIGN KEY (emp_id)
        REFERENCES Employee (emp_id)
);

CREATE TABLE paid_by (
    er_id INT,
    p_id INT,
    PRIMARY KEY (er_id , p_id),
    FOREIGN KEY (er_id)
        REFERENCES Expense_Request (er_id)
        ON DELETE CASCADE,
    FOREIGN KEY (p_id)
        REFERENCES Payments (p_id)
        ON DELETE CASCADE
);

CREATE TABLE Approval (
    app_id INT PRIMARY KEY,
    app_date DATE,
    decision VARCHAR(50),
    app_comment VARCHAR(200),
    emp_id INT NOT NULL,
    er_id INT NOT NULL UNIQUE,
    FOREIGN KEY (emp_id)
        REFERENCES Employee (emp_id),
    FOREIGN KEY (er_id)
        REFERENCES Expense_Request (er_id)
        ON DELETE CASCADE
);

-- ---------------------------------------------------------------------
-- Sample data (insert order follows the foreign keys)
-- ---------------------------------------------------------------------
INSERT INTO Role VALUES
    (1, 'Employee'),
    (2, 'Manager'),
    (3, 'Finance Officer'),
    (4, 'Administrator');

INSERT INTO Budget VALUES
    (1, 250000),
    (2, 120000),
    (3, 90000),
    (4, 60000),
    (5, 40000);

INSERT INTO Department VALUES
    (1, 'Engineering', 1),
    (2, 'Marketing', 2),
    (3, 'Finance', 3),
    (4, 'Operations', 4),
    (5, 'People', 5);

INSERT INTO Employee VALUES
    (1,  'Ayşe Kaya',      'ayse.kaya@launchledger.io',      2, 1),
    (2,  'Burak Demir',    'burak.demir@launchledger.io',    1, 1),
    (3,  'Selin Aydın',    'selin.aydin@launchledger.io',    1, 1),
    (4,  'Kerem Şahin',    'kerem.sahin@launchledger.io',    2, 2),
    (5,  'Zeynep Yıldız',  'zeynep.yildiz@launchledger.io',  1, 2),
    (6,  'Emre Çelik',     'emre.celik@launchledger.io',     3, 3),
    (7,  'Deniz Arslan',   'deniz.arslan@launchledger.io',   3, 3),
    (8,  'Can Öztürk',     'can.ozturk@launchledger.io',     2, 4),
    (9,  'Elif Koç',       'elif.koc@launchledger.io',       1, 4),
    (10, 'Mert Aksoy',     'mert.aksoy@launchledger.io',     4, 5),
    (11, 'Ece Polat',      'ece.polat@launchledger.io',      1, 5),
    (12, 'Onur Erdem',     'onur.erdem@launchledger.io',     1, 1);

INSERT INTO Invester VALUES
    (1, 'Bosphorus Ventures', 'deals@bosphorusvc.example'),
    (2, 'Anatolia Angels',    '+90 212 555 0101'),
    (3, 'Northwind Capital',  'invest@northwind.example'),
    (4, 'Seed Istanbul',      'hello@seedist.example');

INSERT INTO contacts VALUES
    (1, 1), (6, 1), (6, 2), (10, 3), (4, 4), (7, 2);

INSERT INTO Payments VALUES
    (1,  1499.00, '2026-09-03', 'Credit Card',   NULL),
    (2,  8200.00, '2026-09-10', 'Bank Transfer', 1),
    (3,   640.50, '2026-09-18', 'Credit Card',   NULL),
    (4, 12500.00, '2026-10-01', 'Bank Transfer', 2),
    (5,   299.00, '2026-10-05', 'Credit Card',   NULL),
    (6,  3150.00, '2026-10-14', 'Bank Transfer', NULL),
    (7,   980.00, '2026-10-22', 'Corporate Card', NULL),
    (8, 25000.00, '2026-11-02', 'Bank Transfer', 3),
    (9,   459.90, '2026-11-09', 'Credit Card',   NULL),
    (10, 1875.00, '2026-11-20', 'Corporate Card', 4);

INSERT INTO Receipts VALUES
    (1,  '2026-09-03', 'https://files.launchledger.io/receipts/r-0001.pdf', 1),
    (2,  '2026-09-11', 'https://files.launchledger.io/receipts/r-0002.pdf', 2),
    (3,  '2026-09-18', 'https://files.launchledger.io/receipts/r-0003.pdf', 3),
    (4,  '2026-10-02', 'https://files.launchledger.io/receipts/r-0004.pdf', 4),
    (5,  '2026-10-05', 'https://files.launchledger.io/receipts/r-0005.pdf', 5),
    (6,  '2026-10-15', 'https://files.launchledger.io/receipts/r-0006.pdf', 6),
    (7,  '2026-10-22', 'https://files.launchledger.io/receipts/r-0007.pdf', 7),
    (8,  '2026-11-03', 'https://files.launchledger.io/receipts/r-0008.pdf', 8);

INSERT INTO Subscription VALUES
    (1, 'Cloud Hosting',      'Credit Card'),
    (2, 'Design Tools',       'Credit Card'),
    (3, 'CRM Platform',       'Bank Transfer'),
    (4, 'Accounting Software','Corporate Card'),
    (5, 'Team Chat',          'Credit Card');

INSERT INTO has3 VALUES
    (1, 1), (1, 5), (2, 2), (2, 3), (3, 4), (4, 5), (5, 5);

INSERT INTO paid_by2 VALUES
    (1, 1), (2, 5), (3, 6), (4, 7), (5, 9);

INSERT INTO allocated_from VALUES
    (1, 1), (1, 2), (2, 4), (2, 5), (3, 7), (4, 3), (1, 8), (5, 10);

INSERT INTO Expense_Request VALUES
    (1,  '2026-09-01', 'Approved',  1499.00, 'Software',         'Annual cloud hosting top-up',          2),
    (2,  '2026-09-08', 'Approved',  8200.00, 'Equipment',        'Laptops for two new engineers',        3),
    (3,  '2026-09-15', 'Approved',   640.50, 'Travel',           'Client visit to Ankara',               9),
    (4,  '2026-09-28', 'Approved', 12500.00, 'Marketing',        'Q4 launch campaign ads',               5),
    (5,  '2026-10-12', 'Approved',  3150.00, 'External Service', 'Legal review of investor agreement',   7),
    (6,  '2026-10-20', 'Approved',   980.00, 'Office',           'Ergonomic chairs for operations',      9),
    (7,  '2026-11-01', 'Rejected',  4300.00, 'Travel',           'Conference trip to Berlin',            12),
    (8,  '2026-11-18', 'Approved',  1875.00, 'Training',         'Online course licenses',               11),
    (9,  '2026-12-02', 'Pending',    720.00, 'Software',         'Figma seat upgrade',                   5),
    (10, '2026-12-05', 'Pending',   2400.00, 'Equipment',        'External monitors',                    2),
    (11, '2026-12-09', 'Pending',    350.00, 'Office',           'Coffee machine service',               11),
    (12, '2026-12-11', 'Pending',   5600.00, 'External Service', 'Penetration test for the app',         3);

INSERT INTO paid_by VALUES
    (1, 1), (2, 2), (3, 3), (4, 4), (5, 6), (6, 7), (8, 10);

INSERT INTO Approval VALUES
    (1, '2026-09-02', 'Approved', 'Within engineering budget',          1, 1),
    (2, '2026-09-09', 'Approved', 'Hiring plan confirmed',              1, 2),
    (3, '2026-09-16', 'Approved', NULL,                                 8, 3),
    (4, '2026-09-30', 'Approved', 'Campaign approved by marketing lead',4, 4),
    (5, '2026-10-13', 'Approved', 'Required before signing',            6, 5),
    (6, '2026-10-21', 'Approved', NULL,                                 8, 6),
    (7, '2026-11-03', 'Rejected', 'Travel freeze until Q1',             1, 7),
    (8, '2026-11-19', 'Approved', 'Approved under training budget',     10, 8);
