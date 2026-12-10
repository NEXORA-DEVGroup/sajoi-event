// N'affiche que les quartiers de la ville choisie.
(function () {
    var ville = document.getElementById("id_ville");
    var secteur = document.getElementById("id_secteur");
    if (!ville || !secteur) return;

    function filtrer() {
        var choisie = ville.value;
        var selectionValide = false;
        Array.prototype.forEach.call(secteur.options, function (option) {
            if (!option.value) { option.hidden = false; return; }
            var correspond = option.dataset.ville === choisie;
            option.hidden = !correspond;
            option.disabled = !correspond;
            if (correspond && option.selected) selectionValide = true;
        });
        if (!selectionValide) secteur.value = "";
    }

    ville.addEventListener("change", filtrer);
    filtrer();
})();