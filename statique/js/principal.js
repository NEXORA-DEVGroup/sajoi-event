// Scripts communs : menu repliable sur mobile
(function () {
  var bouton = document.querySelector('.burger');
  var menu = document.getElementById('menu-principal');
  if (!bouton || !menu) return;

  function basculer(ouvrir) {
    menu.classList.toggle('ouvert', ouvrir);
    bouton.setAttribute('aria-expanded', ouvrir ? 'true' : 'false');
  }

  bouton.addEventListener('click', function () {
    basculer(!menu.classList.contains('ouvert'));
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && menu.classList.contains('ouvert')) {
      basculer(false);
      bouton.focus();
    }
  });
})();

// Diaporama de l'accueil : une image toutes les 3 secondes, en pause au survol, au clavier ou sur demande
(function () {
  var conteneur = document.querySelector('.diaporama');
  if (!conteneur) return;
  var diapos = conteneur.querySelectorAll('.diapo');
  if (diapos.length < 2) return;
  var points = conteneur.querySelectorAll('.diapo-points span');
  var delai = parseInt(conteneur.getAttribute('data-delai'), 10) || 3000;
  var btnPause = conteneur.querySelector('.diapo-pause');
  var courant = 0, minuteur = null, pauseManuelle = false, survol = false;

  function afficher(i) {
    courant = (i + diapos.length) % diapos.length;
    for (var k = 0; k < diapos.length; k++) {
      diapos[k].classList.toggle('active', k === courant);
      diapos[k].setAttribute('aria-hidden', k === courant ? 'false' : 'true');
      if (points[k]) points[k].classList.toggle('actif', k === courant);
    }
  }
  function arreter() { if (minuteur) { clearInterval(minuteur); minuteur = null; } }
  function demarrer() {
    arreter();
    if (pauseManuelle || survol || document.hidden) return;
    minuteur = setInterval(function () { afficher(courant + 1); }, delai);
  }
  function majPause() {
    if (!btnPause) return;
    btnPause.setAttribute('aria-pressed', pauseManuelle ? 'true' : 'false');
    btnPause.innerHTML = pauseManuelle ? '&#9654;' : '&#10074;&#10074;';
    btnPause.setAttribute('aria-label', pauseManuelle ? 'Reprendre le défilement' : 'Mettre le défilement en pause');
  }

  conteneur.querySelector('.diapo-precedent').addEventListener('click', function () { afficher(courant - 1); demarrer(); });
  conteneur.querySelector('.diapo-suivant').addEventListener('click', function () { afficher(courant + 1); demarrer(); });
  if (btnPause) btnPause.addEventListener('click', function () { pauseManuelle = !pauseManuelle; majPause(); demarrer(); });
  conteneur.addEventListener('mouseenter', function () { survol = true; arreter(); });
  conteneur.addEventListener('mouseleave', function () { survol = false; demarrer(); });
  conteneur.addEventListener('focusin', function () { survol = true; arreter(); });
  conteneur.addEventListener('focusout', function () { survol = false; demarrer(); });
  document.addEventListener('visibilitychange', demarrer);

  for (var k = 1; k < diapos.length; k++) diapos[k].setAttribute('aria-hidden', 'true');
  majPause();
  demarrer();
})();
