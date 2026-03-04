# 🛒 Discord Shop Bot

Bot Discord complet pour une boutique de produits digitaux avec PayPal / Crypto.

---

## ⚙️ Installation

```bash
pip install -r requirements.txt
```

---

## 🔧 Configuration (`config.json`)

| Clé | Description |
|-----|-------------|
| `token` | Token de ton bot Discord |
| `admin_ids` | Liste des IDs Discord des admins |
| `admin_role_id` | ID du rôle admin sur le serveur |
| `log_channel_id` | ID du salon pour les logs |
| `ticket_category_id` | ID de la catégorie pour les tickets |

Modifie aussi dans `cogs/shop.py` :
```python
PAYMENT_INFO = {
    "paypal": "paypal.me/TON_LIEN",
    "btc":    "TON_ADRESSE_BTC",
    "ltc":    "TON_ADRESSE_LTC",
    "eth":    "TON_ADRESSE_ETH",
}
```

---

## 🚀 Lancement

```bash
python main.py
```

---

## 📋 Commandes

### 🛍️ Boutique (utilisateurs)

| Commande | Description |
|----------|-------------|
| `/shop` | Afficher la boutique par catégorie |
| `/acheter <id> [quantite]` | Ajouter un produit au panier |
| `/panier` | Voir son panier + Commander |
| `/retirer <id>` | Retirer un produit du panier |
| `/historique` | Voir son historique de commandes |
| `/commande <id>` | Détail d'une commande |
| `/ticket [order_id]` | Ouvrir un ticket de support |

### 🔐 Admin

| Commande | Description |
|----------|-------------|
| `/admin ajouter` | Ajouter un produit (modal) |
| `/admin supprimer <id>` | Désactiver un produit |
| `/admin produits` | Voir tous les produits |
| `/admin valider <id>` | Valider une commande manuellement |
| `/admin refuser <id>` | Refuser une commande |
| `/admin logs` | Voir les derniers logs |

---

## 🔄 Flux d'achat

```
/shop → Voir les produits
  ↓
/acheter <id> → Ajouter au panier
  ↓
/panier → Commander
  ↓
Choisir méthode (PayPal / BTC / LTC / ETH)
  ↓
Payer à l'adresse indiquée
  ↓
/ticket → Envoyer preuve de paiement
  ↓
Admin valide → Rôle/Fichier envoyé automatiquement
```

---

## 📦 Fonctionnalités

- ✅ Boutique par catégories (menus déroulants)
- ✅ Panier multi-produits
- ✅ Paiement PayPal, BTC, LTC, ETH
- ✅ Système de tickets avec fermeture automatique
- ✅ Validation manuelle des commandes par l'admin
- ✅ Attribution automatique de rôles après validation
- ✅ Envoi de fichiers/liens après validation
- ✅ Historique des commandes
- ✅ Logs de toutes les actions
- ✅ Gestion du stock

---

## 🗄️ Base de données

SQLite auto-générée au démarrage (`shop.db`) avec les tables :
- `products` — Catalogue
- `cart` — Paniers en cours
- `orders` — Commandes
- `tickets` — Tickets support
- `logs` — Journal des actions
