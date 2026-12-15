\getenv owner_password POSTGRES_OWNER_PASSWORD
\getenv app_password POSTGRES_APP_PASSWORD

CREATE ROLE neuro_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE neuro_app LOGIN PASSWORD :'app_password';
CREATE DATABASE neuroai_dev OWNER neuro_owner;

\connect neuroai_dev

CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS btree_gist;
