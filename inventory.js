/* ================= PRODUCT DATA ================= */
const products = [
  {
    id: 1,
    name: "Epox 2",
    price: 39.99,
    stock: 5,
    description: "A unique handmade item created with care.",
    images: [
      "Bild-product-1.jpeg",
      "Bild-product-2.jpeg",
      "Bild-product-3.jpeg",
      "Bild-product-4.jpeg"
    ]
  },

];

/* ================= CART STORAGE ================= */
let cart = [];

function loadCart() {
  const saved = localStorage.getItem("cart");
  cart = saved ? JSON.parse(saved) : [];
}

function saveCart() {
  localStorage.setItem("cart", JSON.stringify(cart));
}

/* ================= INITIALIZATION ================= */
window.addEventListener("load", () => {
  loadCart();
  renderMiniCart();
  renderCartPage();
  renderProducts();
});

/* ================= PRODUCT PAGE ================= */
function renderProducts() {
  const grid = document.getElementById("productsGrid");
  if (!grid) return;

  grid.innerHTML = "";

  products.forEach(product => {
    const card = document.createElement("div");
    card.className = "product-card";
    card.onclick = () => openModal(product.id);

    card.innerHTML = `
      <img src="${product.images[0]}" alt="${product.name}">
      <h3>${product.name}</h3>
      <p class="price">€${product.price.toFixed(2)}</p>
    `;

    grid.appendChild(card);
  });
}

/* ================= MODAL ================= */
const modal = document.getElementById("productModal");

function openModal(productId) {
  const product = products.find(p => p.id === productId);
  if (!product) return;

  document.getElementById("modalTitle").textContent = product.name;
  document.getElementById("modalPrice").textContent = `€${product.price.toFixed(2)}`;
  document.getElementById("modalDescription").textContent = product.description;

  const stockText = document.getElementById("modalStock");
  if (stockText) {
    stockText.textContent = `Stock: ${product.stock} left`;
  }

  const mainImg = document.getElementById("mainImage");
  mainImg.src = product.images[0];

  const thumbContainer = document.getElementById("thumbnails");
  if (thumbContainer) {
    thumbContainer.innerHTML = "";

    product.images.forEach(imgSrc => {
      const thumb = document.createElement("http://127.0.0.1:4242/imgSrc");
      thumb.src = imgSrc;
      thumb.onclick = (e) => {
        e.stopPropagation();
        mainImg.src = imgSrc;
      };
      thumbContainer.appendChild(thumb);
    });
  }

  const btn = document.getElementById("modalAddBtn");
  if (btn) {
    const newBtn = btn.cloneNode(true);
    btn.parentNode.replaceChild(newBtn, btn);

    if (product.stock === 0) {
      newBtn.textContent = "Out of Stock";
      newBtn.disabled = true;
      newBtn.style.background = "#ccc";
    } else {
      newBtn.textContent = "Add to Cart";
      newBtn.disabled = false;
      newBtn.style.background = "";
      newBtn.onclick = () => addToCart(product.id);
    }
  }

  if (modal) modal.style.display = "flex";
}

function closeModal() {
  if (modal) modal.style.display = "none";
}

window.onclick = function (event) {
  if (event.target === modal) closeModal();
};

/* ================= CART LOGIC ================= */
function addToCart(productId) {
  const product = products.find(p => p.id === productId);
  if (!product) return;

  const cartItem = cart.find(item => item.id === productId);
  const currentQty = cartItem ? cartItem.qty : 0;

  if (currentQty >= product.stock) {
    alert(`We only have ${product.stock} of this product`);
    return;
  }

  if (cartItem) {
    cartItem.qty++;
  } else {
    cart.push({
      id: product.id,
      name: product.name,
      price: product.price,
      qty: 1
    });
  }

  saveCart();
  renderMiniCart();
  renderCartPage();
  showAddFeedback();
}

function removeFromCart(productId) {
  cart = cart.filter(item => item.id !== productId);
  saveCart();
  renderMiniCart();
  renderCartPage();
}

/* ================= CART PAGE ================= */
function renderCartPage() {
  const container = document.getElementById("cart-items-container");
  const totalEl = document.getElementById("cart-page-total");
  const checkoutBtn = document.getElementById("checkoutBtn");

  if (!container) return;

  container.innerHTML = "";
  let total = 0;

  if (cart.length === 0) {
    container.innerHTML = "<p>Your cart is empty.</p>";
    if (totalEl) totalEl.textContent = "0.00";
    if (checkoutBtn) checkoutBtn.disabled = true;
    return;
  }

  cart.forEach(item => {
    const itemTotal = item.price * item.qty;
    total += itemTotal;

    const row = document.createElement("div");
    row.className = "cart-item-row";
    row.innerHTML = `
      <div class="cart-info"><strong>${item.name}</strong></div>
      <div>€${item.price.toFixed(2)}</div>
      <div>${item.qty}</div>
      <div>€${itemTotal.toFixed(2)}</div>
      <div>
        <button onclick="removeFromCart(${item.id})" style="color:red; cursor:pointer; border:none; background:none; font-weight:bold;">X</button>
      </div>
    `;
    container.appendChild(row);
  });

  if (totalEl) totalEl.textContent = total.toFixed(2);
  if (checkoutBtn) checkoutBtn.disabled = false;
}

/* ================= MINI CART ================= */
function renderMiniCart() {
  const container = document.getElementById("mini-cart-items");
  const totalEl = document.getElementById("mini-cart-total");

  if (!container || !totalEl) return;

  container.innerHTML = "";
  let total = 0;

  if (cart.length === 0) {
    container.innerHTML = "<p class='mini-empty'>Cart is empty</p>";
    totalEl.textContent = "0.00";
    return;
  }

  cart.forEach(item => {
    total += item.price * item.qty;
    const row = document.createElement("div");
    row.className = "mini-cart-row";
    row.innerHTML = `
      <span>${item.name}</span>
      <span>${item.qty} × €${item.price.toFixed(2)}</span>
    `;
    container.appendChild(row);
  });

  totalEl.textContent = total.toFixed(2);
}

/* ================= CHECKOUT ================= */
async function checkout() {
  try {
    if (cart.length === 0) {
      alert("Your cart is empty.");
      return;
    }

    const res = await fetch("http://127.0.0.1:4242/create-checkout", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(cart)
    });

    const data = await res.json();

    if (!res.ok) {
      alert(data.error || "Checkout failed.");
      return;
    }

    window.location.href = data.url;
  } catch (error) {
    console.error(error);
    alert("Could not connect to checkout server.");
  }
}

/* ================= FEEDBACK ================= */
function showAddFeedback() {
  const btn = document.getElementById("modalAddBtn");
  if (!btn) return;

  const originalText = btn.textContent;
  btn.textContent = "✓ Added!";
  btn.style.backgroundColor = "#4CAF50";
  btn.disabled = true;

  setTimeout(() => {
    btn.textContent = originalText;
    btn.style.backgroundColor = "";
    btn.disabled = false;
  }, 1500);
}