// Show where you are: the side menu is long, and Furo leaves it at the top
document.addEventListener("DOMContentLoaded", () => {
	const menu = document.querySelector(".sidebar-scroll");
	const page = document.querySelector(".sidebar-tree .current-page");
	if (!menu || !page) return;
	const distance = page.getBoundingClientRect().top - menu.getBoundingClientRect().top;
	if (distance > menu.clientHeight * 0.7) menu.scrollTop += distance - menu.clientHeight / 3;
});
