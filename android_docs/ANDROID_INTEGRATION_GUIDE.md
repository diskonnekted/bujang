# Panduan Integrasi Backend ke Aplikasi Android

Dokumen ini menjelaskan cara menghubungkan aplikasi Android (Kotlin / Jetpack Compose / XML) ke backend **Bujang (Budget Urip Jawa Tengah)**.

---

## 1. Konfigurasi Konektivitas Jaringan Android

### A. Izin Internet & Network Security Config
Buka `app/src/main/AndroidManifest.xml` pada proyek Android Studio Anda, tambahkan izin internet:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.example.bujang">

    <!-- Izin Akses Jaringan -->
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />

    <application
        android:allowBackup="true"
        android:icon="@mipmap/ic_launcher"
        android:label="@string/app_name"
        android:usesCleartextTraffic="true" <!-- Wajib aktif untuk pengujian HTTP lokal (non-HTTPS) -->
        android:theme="@style/Theme.Bujang">
        ...
    </application>
</manifest>
```

### B. Base URL Berdasarkan Perangkat Pengujian
| Target Perangkat | Alamat Base URL | Keterangan |
| :--- | :--- | :--- |
| **Android Emulator Resmi (AVD)** | `http://10.0.2.2:8000/` | IP alias khusus emulator untuk mengakses `localhost` laptop/PC |
| **Genymotion Emulator** | `http://10.0.3.2:8000/` | IP gateway default Genymotion |
| **HP Android Fisik (Kabel / WiFi)** | `http://192.168.x.x:8000/` | Gunakan alamat IP lokal PC Anda (pastikan satu jaringan WiFi) |
| **Server Production (VPS/Cloud)** | `https://api.domainanda.com/` | Gunakan domain HTTPS publik |

---

## 2. Dependensi Gradle (build.gradle.kts / build.gradle)

Tambahkan Retrofit dan Converter (Gson atau Kotlinx Serialization):

```kotlin
dependencies {
    // Retrofit & OkHttp
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // Coroutines & Lifecycle ViewModel
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
}
```

---

## 3. Data Model Kotlin (DTO)

### A. Model Autentikasi Pengguna (`Auth.kt`)
```kotlin
package com.example.bujang.data.model

import com.google.gson.annotations.SerializedName

data class User(
    @SerializedName("id") val id: Int,
    @SerializedName("name") val name: String,
    @SerializedName("email") val email: String,
    @SerializedName("created_at") val createdAt: String
)

data class LoginRequest(
    val email: String,
    val password: String
)

data class RegisterRequest(
    val name: String,
    val email: String,
    val password: String
)

data class TokenResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    @SerializedName("user") val user: User
)
```

### B. Model Pemasukan (`Income.kt`)
```kotlin
package com.example.bujang.data.model

import com.google.gson.annotations.SerializedName

data class Income(
    @SerializedName("id") val id: Int,
    @SerializedName("title") val title: String,
    @SerializedName("category") val category: String,
    @SerializedName("income_type") val incomeType: String, // "salary", "side_income", "investment", "other"
    @SerializedName("amount") val amount: Double,
    @SerializedName("date") val date: String, // "YYYY-MM-DD"
    @SerializedName("source_or_client") val sourceOrClient: String?,
    @SerializedName("notes") val notes: String?,
    @SerializedName("created_at") val createdAt: String
)

data class IncomeCreateRequest(
    val title: String,
    val category: String,
    val income_type: String,
    val amount: Double,
    val date: String,
    val source_or_client: String? = null,
    val notes: String? = null
)
```

### B. Model Pengeluaran (`Expense.kt`)
```kotlin
package com.example.bujang.data.model

import com.google.gson.annotations.SerializedName

data class Expense(
    @SerializedName("id") val id: Int,
    @SerializedName("title") val title: String,
    @SerializedName("category") val category: String,
    @SerializedName("amount") val amount: Double,
    @SerializedName("quantity") val quantity: Double?,
    @SerializedName("unit") val unit: String?,
    @SerializedName("unit_price") val unitPrice: Double?,
    @SerializedName("price_reference_id") val priceReferenceId: Int?,
    @SerializedName("price_reference_name") val priceReferenceName: String?,
    @SerializedName("benchmark_price") val benchmarkPrice: Double?,
    @SerializedName("date") val date: String,
    @SerializedName("payment_method") val paymentMethod: String?,
    @SerializedName("notes") val notes: String?,
    @SerializedName("created_at") val createdAt: String
)

data class ExpenseCreateRequest(
    val title: String,
    val category: String,
    val amount: Double,
    val quantity: Double? = 1.0,
    val unit: String? = null,
    val unit_price: Double? = null,
    val price_reference_id: Int? = null,
    val date: String,
    val payment_method: String = "Tunai",
    val notes: String? = null
)
```

### C. Model Katalog Harga Acuan Jateng (`PriceReference.kt`)
```kotlin
package com.example.bujang.data.model

import com.google.gson.annotations.SerializedName

data class PriceReference(
    @SerializedName("id") val id: Int,
    @SerializedName("name") val name: String,
    @SerializedName("category") val category: String,
    @SerializedName("region") val region: String,
    @SerializedName("unit") val unit: String,
    @SerializedName("standard_price") val standardPrice: Double,
    @SerializedName("price_min") val priceMin: Double?,
    @SerializedName("price_max") val priceMax: Double?,
    @SerializedName("is_custom") val isCustom: Int,
    @SerializedName("notes") val notes: String?,
    @SerializedName("updated_at") val updatedAt: String
)
```

### D. Model Analitik Keuangan (`AnalyticsSummary.kt`)
```kotlin
package com.example.bujang.data.model

import com.google.gson.annotations.SerializedName

data class AnalyticsSummary(
    @SerializedName("month_year") val monthYear: String,
    @SerializedName("total_income") val totalIncome: Double,
    @SerializedName("salary_income") val salaryIncome: Double,
    @SerializedName("side_income") val sideIncome: Double,
    @SerializedName("investment_income") val investmentIncome: Double,
    @SerializedName("side_income_percentage") val sideIncomePercentage: Double,
    @SerializedName("total_expense") val totalExpense: Double,
    @SerializedName("net_savings") val netSavings: Double,
    @SerializedName("savings_rate_percentage") val savingsRatePercentage: Double,
    @SerializedName("daily_average_expense") val dailyAverageExpense: Double,
    @SerializedName("transaction_count") val transactionCount: Int
)

data class JatengComparisonResponse(
    @SerializedName("month_year") val monthYear: String,
    @SerializedName("total_items_compared") val totalItemsCompared: Int,
    @SerializedName("total_actual_spent") val totalActualSpent: Double,
    @SerializedName("total_benchmark_equivalent") val totalBenchmarkEquivalent: Double,
    @SerializedName("net_difference") val netDifference: Double,
    @SerializedName("net_difference_percentage") val netDifferencePercentage: Double,
    @SerializedName("items") val items: List<JatengComparisonItem>
)

data class JatengComparisonItem(
    val expense_id: Int,
    val expense_title: String,
    val standard_item_name: String,
    val user_unit_price: Double,
    val benchmark_price: Double,
    val diff_nominal_per_unit: Double,
    val diff_percentage: Double,
    val status: String // "cheaper", "fair", "expensive"
)
```

---

## 4. Retrofit API Service Interface (`BudgetApiService.kt`)

```kotlin
package com.example.bujang.data.api

import com.example.budgetku.data.model.*
import retrofit2.Response
import retrofit2.http.*

interface BudgetApiService {

    // --- AUTENTIKASI MULTI-USER ---
    @POST("api/auth/register")
    suspend fun register(@Body request: RegisterRequest): Response<TokenResponse>

    @POST("api/auth/login")
    suspend fun login(@Body request: LoginRequest): Response<TokenResponse>

    @GET("api/auth/me")
    suspend fun getProfile(): Response<User>

    // --- ANALITIK ---
    @GET("api/analytics/summary")
    suspend fun getSummary(
        @Query("month_year") monthYear: String? = null
    ): Response<AnalyticsSummary>

    @GET("api/analytics/jateng-comparison")
    suspend fun getJatengComparison(
        @Query("month_year") monthYear: String? = null
    ): Response<JatengComparisonResponse>

    // --- PEMASUKAN (Gaji & Sampingan) ---
    @GET("api/incomes")
    suspend fun getIncomes(
        @Query("month_year") monthYear: String? = null,
        @Query("income_type") incomeType: String? = null
    ): Response<List<Income>>

    @POST("api/incomes")
    suspend fun createIncome(
        @Body request: IncomeCreateRequest
    ): Response<Income>

    @DELETE("api/incomes/{id}")
    suspend fun deleteIncome(@Path("id") id: Int): Response<Map<String, String>>

    // --- PENGELUARAN RUMAH TANGGA ---
    @GET("api/expenses")
    suspend fun getExpenses(
        @Query("month_year") monthYear: String? = null,
        @Query("category") category: String? = null
    ): Response<List<Expense>>

    @POST("api/expenses")
    suspend fun createExpense(
        @Body request: ExpenseCreateRequest
    ): Response<Expense>

    @DELETE("api/expenses/{id}")
    suspend fun deleteExpense(@Path("id") id: Int): Response<Map<String, String>>

    // --- KATALOG HARGA ACUAN JAWA TENGAH ---
    @GET("api/prices")
    suspend fun getPrices(
        @Query("category") category: String? = null,
        @Query("search") search: String? = null
    ): Response<List<PriceReference>>

    @POST("api/prices")
    suspend fun createCustomPrice(
        @Body request: Map<String, Any>
    ): Response<PriceReference>
}
```

---

## 5. Inisialisasi Retrofit Client (`ApiClient.kt`)

```kotlin
package com.example.bujang.data.api

import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object ApiClient {
    // Gunakan 10.0.2.2 untuk Android Emulator bawaan Android Studio
    private const val BASE_URL = "http://10.0.2.2:8080/"

    // Variabel token yang disimpan setelah login
    var userToken: String? = null

    private val authInterceptor = Interceptor { chain ->
        val original = chain.request()
        val builder = original.newBuilder()
        userToken?.let { token ->
            builder.addHeader("Authorization", "Bearer $token")
        }
        chain.proceed(builder.build())
    }

    private val logging = HttpLoggingInterceptor().apply {
        level = HttpLoggingInterceptor.Level.BODY
    }

    private val okHttpClient = OkHttpClient.Builder()
        .addInterceptor(authInterceptor)
        .addInterceptor(logging)
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(15, TimeUnit.SECONDS)
        .build()

    val apiService: BudgetApiService by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(BudgetApiService::class.java)
    }
}
```

---

## 6. Contoh Penggunaan di ViewModel (Jetpack Compose / Coroutines)

```kotlin
package com.example.bujang.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.bujang.data.api.ApiClient
import com.example.bujang.data.model.AnalyticsSummary
import com.example.bujang.data.model.Expense
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

class BudgetViewModel : ViewModel() {

    private val _summary = MutableStateFlow<AnalyticsSummary?>(null)
    val summary: StateFlow<AnalyticsSummary?> = _summary

    private val _expenses = MutableStateFlow<List<Expense>>(emptyList())
    val expenses: StateFlow<List<Expense>> = _expenses

    private val _isLoading = MutableStateFlow(false)
    val isLoading: StateFlow<Boolean> = _isLoading

    fun fetchDashboard(monthYear: String = "2026-11") {
        viewModelScope.launch {
            _isLoading.value = true
            try {
                val sumRes = ApiClient.apiService.getSummary(monthYear)
                if (sumRes.isSuccessful) {
                    _summary.value = sumRes.body()
                }

                val expRes = ApiClient.apiService.getExpenses(monthYear)
                if (expRes.isSuccessful) {
                    _expenses.value = expRes.body() ?: emptyList()
                }
            } catch (e: Exception) {
                e.printStackTrace()
            } finally {
                _isLoading.value = false
            }
        }
    }
}
```

---

## 7. Verifikasi & Pengujian Langsung
1. Jalankan backend: `python run.py` (akan mengikat host `0.0.0.0:8000`).
2. Buka Swagger docs di browser: `http://localhost:8000/docs`.
3. Dari Android Emulator, buka browser bawaan di emulator lalu kunjungi `http://10.0.2.2:8000/api/health` untuk memastikan koneksi HTTP berhasil (`{"status":"healthy",...}`).
