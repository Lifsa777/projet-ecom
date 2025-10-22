-- Création du Data Warehouse
--  Schéma en Étoile

-- On nettoie d'abord au cas où les tables existent déjà
DROP TABLE IF EXISTS F_Ventes;
DROP TABLE IF EXISTS D_Temps;
DROP TABLE IF EXISTS D_Clients;
DROP TABLE IF EXISTS D_Produits;
DROP TABLE IF EXISTS D_Vendeurs;

-- DIMENSION: D_Clients
CREATE TABLE D_Clients (
    client_id_unique VARCHAR(255) PRIMARY KEY,
    client_id VARCHAR(255),
    client_ville VARCHAR(255),
    client_etat CHAR(2)
);

-- DIMENSION: D_Produits
CREATE TABLE D_Produits (
    produit_id VARCHAR(255) PRIMARY KEY,
    produit_categorie_nom VARCHAR(255),
    produit_nom_longueur INT,
    produit_description_longueur INT,
    produit_photos_qty INT,
    produit_poids_g INT,
    produit_longueur_cm INT,
    produit_hauteur_cm INT,
    produit_largeur_cm INT
);

-- DIMENSION: D_Vendeurs
CREATE TABLE D_Vendeurs (
    vendeur_id VARCHAR(255) PRIMARY KEY,
    vendeur_ville VARCHAR(255),
    vendeur_etat CHAR(2)
);

-- DIMENSION: D_Temps
CREATE TABLE D_Temps (
    date_id INT PRIMARY KEY, -- Format YYYYMMDD
    date DATE NOT NULL,
    jour INT NOT NULL,
    mois INT NOT NULL,
    annee INT NOT NULL,
    trimestre INT NOT NULL,
    jour_semaine INT NOT NULL,
    nom_jour_semaine VARCHAR(10) NOT NULL,
    nom_mois VARCHAR(10) NOT NULL
);

-- TABLE DE FAITS: F_Ventes
CREATE TABLE F_Ventes (
    commande_id VARCHAR(255) NOT NULL,
    item_id INT NOT NULL,
    produit_id VARCHAR(255) NOT NULL,
    vendeur_id VARCHAR(255) NOT NULL,
    client_id_unique VARCHAR(255) NOT NULL,
    date_id INT NOT NULL, -- Clé étrangère vers D_Temps
    prix NUMERIC(10, 2) NOT NULL,
    frais_port NUMERIC(10, 2) NOT NULL,
    PRIMARY KEY (commande_id, item_id),
    FOREIGN KEY (produit_id) REFERENCES D_Produits(produit_id),
    FOREIGN KEY (vendeur_id) REFERENCES D_Vendeurs(vendeur_id),
    FOREIGN KEY (client_id_unique) REFERENCES D_Clients(client_id_unique),
    FOREIGN KEY (date_id) REFERENCES D_Temps(date_id)
);

