// Mise à jour du total du gâteau
// Met à jour le devis du gâteau pendant que le client choisit.
(function () {
    var formulaire = document.getElementById("formulaire-gateau");
    var devis = document.getElementById("devis");
    if (!formulaire || !devis || !window.fetch) return;
    var minuteur = null;

    function majDevis() {
        var donnees = new FormData(formulaire);
        donnees.delete("modele");
        donnees.delete("csrfmiddlewaretoken");
        var adresse = devis.dataset.url + "?" + new URLSearchParams(donnees).toString();
        fetch(adresse)
            .then(function (reponse) { return reponse.text(); })
            .then(function (html) { devis.innerHTML = html; });
    }

    formulaire.addEventListener("input", function () {
        clearTimeout(minuteur);
        minuteur = setTimeout(majDevis, 250);
    });
    majDevis();
})();