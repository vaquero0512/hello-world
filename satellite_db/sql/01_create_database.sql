-- =============================================================
-- 01_create_database.sql
-- Ejecutar como superusuario de PostgreSQL
-- =============================================================

-- Crear base de datos (ejecutar conectado a postgres)
-- CREATE DATABASE satellite_imagery
--     WITH ENCODING = 'UTF8'
--          LC_COLLATE = 'es_PE.UTF-8'
--          LC_CTYPE   = 'es_PE.UTF-8'
--          TEMPLATE   = template0;

-- Conectar a la base de datos y habilitar extensiones:
-- \c satellite_imagery

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- búsqueda de texto rápida
