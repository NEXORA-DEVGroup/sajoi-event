# Modèle de données prévu

| App | Modèles |
|---|---|
| noyau | SiteSettings, Country, City (active ou non), Banner, StaticPage |
| comptes | User, Profile, Role (propriétaire, pâtissier, livreur) |
| tarifs | Currency, PriceGrid (par pays), PriceItem, PriceHistory (date d'effet) |
| catalogue | Category (Pâtisserie, Décoration, Surprise), Product, ProductImage, Stock |
| personnalisation | CakeOption (type, nom, supplément), CakeOrderDetail, DecorationRequest, DecorationPhoto |
| commandes | Cart, CartItem, Order, OrderItem, OrderStatusHistory, DeliveryZone |
| paiements | Payment, PaymentMethod, PaymentProviderConfig (fournisseurs dans `fournisseurs/`) |
| notifications | MessageTemplate (par étape et canal), MessageLog |
| tableau_de_bord | AuditLog (qui a modifié quoi) |
| abonnements (phase 2) | Plan, Subscription, Installment, PartnerAccount, CipsEntry, LaunchQuota |
| services (phase 2) | Service, ServiceRequest |

## Règles à respecter
- Le prix d'une commande est figé à la création (les changements de grille ne touchent pas les commandes passées)
- Prix du gâteau = parts × prix par part + supplément étages + supplément garniture et parfum + supplément personnalisation
- Les statuts de commande suivent l'ordre : reçue, en préparation, en cours de livraison, livrée
- Tout prix, taux ou seuil vient de la base, jamais du code
- CIPS : taux et seuils modifiables, appliqués aux nouveaux partenaires seulement, avec confirmation
- Mensualité manquée : progression CIPS remise à zéro et services pouvant être suspendus
- Une ville inactive ferme les souscriptions et services locaux
