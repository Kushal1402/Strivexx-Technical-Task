-- Runs once, on the db container's first start (docker-entrypoint-initdb.d).
-- Creates the separate database the backend test suite uses.
CREATE DATABASE auth_test;
