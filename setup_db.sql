-- setup_db.sql
-- Run this once to create and populate the employees table.
-- Usage: psql -U <user> -d <dbname> -f setup_db.sql

-- Drop the table if it already exists (safe to re-run)
DROP TABLE IF EXISTS employees;

-- Create the employees table
CREATE TABLE employees (
    id             SERIAL PRIMARY KEY,
    first_name     VARCHAR(100)   NOT NULL,
    last_name      VARCHAR(100)   NOT NULL,
    date_of_joining DATE          NOT NULL,
    department     VARCHAR(100)   NOT NULL,
    level          VARCHAR(50)    NOT NULL,
    salary         NUMERIC(15, 2) NOT NULL
);

-- Insert sample employee data
-- Salary is in INR (1 LPA = 100,000 INR)
INSERT INTO employees (first_name, last_name, date_of_joining, department, level, salary) VALUES
-- Engineering - Q1 2026 joiners
('Arjun',    'Sharma',     '2026-01-15', 'Engineering', 'Senior',  3500000.00),
('Priya',    'Nair',       '2026-02-01', 'Engineering', 'Junior',  1200000.00),
('Rahul',    'Verma',      '2026-03-10', 'Engineering', 'Lead',    5000000.00),
('Sneha',    'Patel',      '2026-01-28', 'Engineering', 'Senior',  3200000.00),
-- Engineering - Q2 2026 joiners
('Kiran',    'Reddy',      '2026-04-05', 'Engineering', 'Manager', 7000000.00),
('Deepak',   'Mehta',      '2026-05-20', 'Engineering', 'Junior',  1100000.00),
-- HR Department
('Ananya',   'Krishnan',   '2026-01-10', 'HR',          'Senior',  2200000.00),
('Vikram',   'Singh',      '2025-11-01', 'HR',          'Manager', 4500000.00),
('Meera',    'Joshi',      '2026-02-14', 'HR',          'Junior',   900000.00),
-- Sales Department
('Rohan',    'Gupta',      '2026-03-01', 'Sales',       'Senior',  2800000.00),
('Pooja',    'Agarwal',    '2025-12-15', 'Sales',       'Lead',    4200000.00),
('Sanjay',   'Iyer',       '2026-01-20', 'Sales',       'Junior',  1000000.00),
('Kavya',    'Pillai',     '2026-04-12', 'Sales',       'Senior',  2600000.00),
-- Finance Department
('Aditya',   'Rao',        '2025-10-01', 'Finance',     'Manager', 6000000.00),
('Nisha',    'Banerjee',   '2026-02-28', 'Finance',     'Senior',  3000000.00),
('Suresh',   'Choudhary',  '2026-03-15', 'Finance',     'Junior',  1300000.00),
-- Product Department
('Divya',    'Menon',      '2026-01-05', 'Product',     'Lead',    4800000.00),
('Amit',     'Tiwari',     '2025-09-01', 'Product',     'Manager', 8000000.00),
('Lakshmi',  'Venkat',     '2026-02-20', 'Product',     'Senior',  3800000.00),
('Nikhil',   'Das',        '2026-03-25', 'Product',     'Junior',  1400000.00);

-- Verify the data was inserted
SELECT COUNT(*) AS total_employees FROM employees;
SELECT department, COUNT(*) AS headcount FROM employees GROUP BY department ORDER BY department;
