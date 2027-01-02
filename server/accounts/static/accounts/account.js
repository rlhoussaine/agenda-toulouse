// Tells the other pages that there is an account. The favourites already in this browser
// are added to it by the next page (src/agenda_toulouse/templates/favourites.html).
if (!localStorage.getItem("account")) {
  localStorage.setItem("favourites-pending", localStorage.getItem("favourites") ?? "{}");
  localStorage.setItem("account", "1");
}
