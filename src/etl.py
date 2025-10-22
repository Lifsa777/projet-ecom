import pandas as pd
from sqlalchemy import create_engine, text # NOUVEAU: Importation de 'text'
from minio import Minio
import io
import logging

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# MinIO (Data Lake)
MINIO_URL = "127.0.0.1:9000"
MINIO_ACCESS = "minioadmin"
MINIO_SECRET = "minioadmin"
MINIO_BUCKET = "olist-brut"

# PostgreSQL (Data Warehouse)
POSTGRES_URL = "postgresql://user:password@localhost:5433/ecom_dwh"

# Liste des fichiers à extraire
FILES_TO_EXTRACT = [
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv"
]

# --- Fonctions ---

def extract_from_minio(client):
    """
    Extrait tous les fichiers CSV nécessaires de MinIO et les retourne comme un dict de DataFrames.
    """
    dataframes = {}
    try:
        for filename in FILES_TO_EXTRACT:
            logging.info(f"Extraction de {filename} depuis MinIO...")
            obj = client.get_object(MINIO_BUCKET, filename)
            data = obj.read()
            dataframes[filename] = pd.read_csv(io.BytesIO(data))
        logging.info("Extraction de MinIO terminée.")
        return dataframes
    except Exception as e:
        logging.error(f"Erreur lors de l'extraction de MinIO : {e}")
        return None

def create_dim_temps(df_orders):
    """
    Crée la dimension Temps à partir de la colonne 'order_purchase_timestamp' des commandes.
    """
    logging.info("Création de D_Temps...")
    # S'assurer que la colonne est au format datetime
    df_orders['order_purchase_timestamp'] = pd.to_datetime(df_orders['order_purchase_timestamp'])
    
    # Obtenir toutes les dates uniques
    dates_uniques = df_orders['order_purchase_timestamp'].dt.date.unique()
    df_temps = pd.DataFrame({'date': dates_uniques})
    
    # Créer les colonnes de la dimension
    df_temps['date_id'] = df_temps['date'].apply(lambda x: int(x.strftime('%Y%m%d')))
    df_temps['jour'] = df_temps['date'].apply(lambda x: x.day)
    df_temps['mois'] = df_temps['date'].apply(lambda x: x.month)
    df_temps['annee'] = df_temps['date'].apply(lambda x: x.year)
    df_temps['trimestre'] = df_temps['date'].apply(lambda x: pd.Timestamp(x).quarter)
    df_temps['jour_semaine'] = df_temps['date'].apply(lambda x: x.weekday()) # Lundi=0, Dimanche=6
    df_temps['nom_jour_semaine'] = df_temps['date'].apply(lambda x: x.strftime('%A'))
    df_temps['nom_mois'] = df_temps['date'].apply(lambda x: x.strftime('%B'))
    
    # Mettre la date_id en clé primaire et s'assurer que 'date' est bien au format date
    df_temps['date'] = pd.to_datetime(df_temps['date'])
    df_temps = df_temps.set_index('date_id')
    return df_temps

def transform_and_load(dataframes, engine):
    """
    Transforme les dataframes bruts et les charge dans le DWH PostgreSQL.
    """
    if dataframes is None:
        logging.error("Aucun dataframe à transformer.")
        return
    
    # --- Nettoyage des dépendances ---
    # Nous supprimons la table de faits (F_Ventes) en premier, car elle dépend des dimensions.
    logging.info("Nettoyage des dépendances: Suppression de F_Ventes si elle existe...")
    with engine.connect() as connection:
        connection.execute(text("DROP TABLE IF EXISTS f_ventes;"))
        connection.commit()

    # --- Transformation et Chargement des DIMENSIONS ---
    
    try:
        # 1. D_Clients
        logging.info("Transformation et chargement de D_Clients...")
        df_clients = dataframes["olist_customers_dataset.csv"]
        df_d_clients = df_clients[['customer_unique_id', 'customer_id', 'customer_city', 'customer_state']]
        df_d_clients = df_d_clients.rename(columns={
            'customer_unique_id': 'client_id_unique',
            'customer_id': 'client_id',
            'customer_city': 'client_ville',
            'customer_state': 'client_etat'
        }).drop_duplicates(subset=['client_id_unique']).set_index('client_id_unique')
        # if_exists='replace' peut maintenant faire un DROP TABLE d_clients sans erreur
        df_d_clients.to_sql('d_clients', con=engine, if_exists='replace', index=True)

        # 2. D_Produits
        logging.info("Transformation et chargement de D_Produits...")
        df_produits = dataframes["olist_products_dataset.csv"]
        df_d_produits = df_produits.rename(columns={
            'product_id': 'produit_id',
            'product_category_name': 'produit_categorie_nom',
            'product_name_lenght': 'produit_nom_longueur',
            'product_description_lenght': 'produit_description_longueur',
            'product_photos_qty': 'produit_photos_qty',
            'product_weight_g': 'produit_poids_g',
            'product_length_cm': 'produit_longueur_cm',
            'product_height_cm': 'produit_hauteur_cm',
            'product_width_cm': 'produit_largeur_cm'
        }).set_index('produit_id')
        df_d_produits.to_sql('d_produits', con=engine, if_exists='replace', index=True)

        # 3. D_Vendeurs
        logging.info("Transformation et chargement de D_Vendeurs...")
        df_vendeurs = dataframes["olist_sellers_dataset.csv"]
        df_d_vendeurs = df_vendeurs.rename(columns={
            'seller_id': 'vendeur_id',
            'seller_city': 'vendeur_ville',
            'seller_state': 'vendeur_etat'
        }).set_index('vendeur_id')
        df_d_vendeurs.to_sql('d_vendeurs', con=engine, if_exists='replace', index=True)

        # 4. D_Temps
        df_orders = dataframes["olist_orders_dataset.csv"]
        df_d_temps = create_dim_temps(df_orders)
        df_d_temps.to_sql('d_temps', con=engine, if_exists='replace', index=True)
        logging.info("D_Temps chargée.")

        # --- Transformation et Chargement de la TABLE DE FAITS ---
        
        logging.info("Transformation de F_Ventes...")
        df_items = dataframes["olist_order_items_dataset.csv"]
        df_orders = dataframes["olist_orders_dataset.csv"] 
        
        # 1. Joindre items et orders pour avoir les dates et les customer_id (Crée df_f_ventes)
        df_f_ventes = pd.merge(
            df_items,
            df_orders[['order_id', 'customer_id', 'order_purchase_timestamp']],
            on='order_id'
        )
        
        # 2. Préparer pour joindre avec D_Clients (Changer le nom de la colonne de jointure)
        df_f_ventes = df_f_ventes.rename(columns={'customer_id': 'client_id'})
        
        # 3. Joindre avec D_Clients pour avoir le client_id_unique
        df_f_ventes = pd.merge(
            df_f_ventes,
            df_d_clients.reset_index()[['client_id', 'client_id_unique']],
            on='client_id' 
        )

        # 4. Créer la date_id (YYYYMMDD) pour la jointure avec D_Temps
        df_f_ventes['order_purchase_timestamp'] = pd.to_datetime(df_f_ventes['order_purchase_timestamp'])
        df_f_ventes['date_id'] = df_f_ventes['order_purchase_timestamp'].dt.strftime('%Y%m%d').astype(int)
        
        # 5. Sélectionner et renommer les colonnes finales
        df_f_ventes_final = df_f_ventes[[
            'order_id',
            'order_item_id',
            'product_id',
            'seller_id',
            'client_id_unique',
            'date_id',
            'price',
            'freight_value'
        ]].rename(columns={
            'order_id': 'commande_id',
            'order_item_id': 'item_id',
            'product_id': 'produit_id',
            'seller_id': 'vendeur_id',
            'price': 'prix',
            'freight_value': 'frais_port'
        })
        
        # 6. Définir la clé primaire composée
        df_f_ventes_final = df_f_ventes_final.set_index(['commande_id', 'item_id'])
        
        logging.info("Chargement de F_Ventes...")
        # 'replace' est correct ici car F_Ventes a été supprimée plus tôt.
        df_f_ventes_final.to_sql('f_ventes', con=engine, if_exists='replace', index=True) 
        
        logging.info("ETL terminé avec succès !")

    except Exception as e:
        logging.error(f"Erreur lors de la transformation ou du chargement : {e}")

# --- Exécution ---

if __name__ == "__main__":
    logging.info("Démarrage du processus ETL...")
    
    try:
        # Connexion MinIO
        client_minio = Minio(MINIO_URL, access_key=MINIO_ACCESS, secret_key=MINIO_SECRET, secure=False)
        # Connexion PostgreSQL
        engine_postgres = create_engine(POSTGRES_URL)
        
        # 1. Extract
        dfs = extract_from_minio(client_minio)
        
        # 2. Transform & Load
        if dfs:
            transform_and_load(dfs, engine_postgres)
            
    except Exception as e:
        logging.critical(f"Échec critique du pipeline ETL : {e}")


